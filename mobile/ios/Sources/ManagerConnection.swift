import Foundation
import Security

typealias JSONObject = [String: Any]

struct Reply {
    let status: Int
    let body: JSONObject

    static func error(_ status: Int, _ message: String) -> Reply {
        Reply(status: status, body: ["error": message])
    }
}

/// Einzige Schnittstelle des Piloten zum Manager. Kein URL-Parameter aus WebKit.
@MainActor
final class ManagerConnection {
    static let operations: Set<String> = [
        "link", "signin", "logout", "home", "ticket", "receipt", "booking",
        "calendar", "inbox", "message", "read", "followup", "workout",
        "logWorkout", "progress", "privacy", "exportData", "deletion"
    ]

    private let origin: String
    private let session: URLSession
    private let clock = ContinuousClock()
    private var device: String?
    private var deadline: ContinuousClock.Instant?
    private var closed = false
    private var authenticating = false
    private var generation = UUID()
    private var expiry: Task<Void, Never>?
    var onExpired: (() -> Void)?

    init?(port: Int) {
        guard (1024...65535).contains(port) else { return nil }
        origin = "https://127.0.0.1:\(port)"
        session = Self.makeSession()
    }

    private static func makeSession() -> URLSession {
        let config = URLSessionConfiguration.ephemeral
        config.tlsMinimumSupportedProtocolVersion = .TLSv13
        config.httpShouldSetCookies = false
        config.httpCookieAcceptPolicy = .never
        config.httpCookieStorage = nil
        config.urlCredentialStorage = nil
        config.urlCache = nil
        config.requestCachePolicy = .reloadIgnoringLocalCacheData
        config.connectionProxyDictionary = [:]
        config.allowsCellularAccess = false
        config.waitsForConnectivity = false
        config.timeoutIntervalForRequest = 15
        config.timeoutIntervalForResource = 20
        return URLSession(configuration: config, delegate: NoRedirect(), delegateQueue: nil)
    }

    var connected: Bool {
        guard !closed, let deadline, device != nil else { return false }
        return clock.now < deadline
    }

    // Nach einer Rückfrage gilt nur noch die ursprüngliche, weiterhin aktive Sitzung.
    func exportPermission() -> @MainActor () -> Bool {
        let issued = generation
        return { [weak self] in
            guard let self else { return false }
            return self.generation == issued && self.connected
        }
    }

    private func forget() {
        expiry?.cancel()
        expiry = nil
        device = nil
        deadline = nil
        generation = UUID()
    }

    private func establish(_ key: String, until end: ContinuousClock.Instant) {
        forget()
        device = key
        deadline = end
        expiry = Task { [weak self] in
            do {
                try await ContinuousClock().sleep(until: end)
            } catch {
                return
            }
            guard let self, self.deadline == end else { return }
            self.forget()
            self.onExpired?()
        }
    }

    func close() {
        guard !closed else { return }
        // Beim Hintergrundwechsel kann iOS die letzte Anfrage abbrechen.
        // Die lokale Sperre hängt nicht von der Antwort des Managers ab.
        if connected, let request = build("logout", body: Data("{}".utf8), key: device) {
            let finalSession = Self.makeSession()
            finalSession.dataTask(with: request).resume()
            finalSession.finishTasksAndInvalidate()
        }
        closed = true
        forget()
        session.invalidateAndCancel()
    }

    private func build(_ op: String, body: Data, key: String?) -> URLRequest? {
        guard Self.operations.contains(op),
              let url = URL(string: origin + "/v1/" + op) else { return nil }
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.httpShouldHandleCookies = false
        request.setValue("no-store", forHTTPHeaderField: "Cache-Control")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue(origin, forHTTPHeaderField: "Origin")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if let key { request.setValue(key, forHTTPHeaderField: "X-Device") }
        request.httpBody = body
        return request
    }

    // Große Datenkopien außerhalb des UI-Actors lesen, auch ohne Content-Length begrenzen.
    private nonisolated static func read(_ bytes: URLSession.AsyncBytes, limit: Int) async throws -> Data {
        var buffer = Data()
        for try await byte in bytes {
            guard buffer.count < limit else { throw URLError(.dataLengthExceedsMaximum) }
            buffer.append(byte)
        }
        return buffer
    }

    func send(_ op: String, body: JSONObject) async -> Reply {
        let missing = Reply.error(401, "Bitte erneut anmelden.")
        let uncertain = Reply.error(0, "Keine Bestätigung erhalten. Bitte den Stand im Studio prüfen.")
        guard !closed, Self.operations.contains(op) else { return .error(400, "Unbekannter Vorgang.") }
        guard let data = try? JSONSerialization.data(withJSONObject: body),
              data.count <= 32768 || (op == "message" && data.count <= 344064) else { return .error(413, "Eingabe zu groß.") }
        let login = op == "link" || op == "signin"
        if login {
            guard !authenticating, device == nil else { return .error(409, "Anmeldung bereits aktiv.") }
            authenticating = true
        } else if !connected {
            return missing
        }
        defer { if login { authenticating = false } }
        guard let request = build(op, body: data, key: login ? nil : device) else {
            return .error(400, "Vorgang prüfen.")
        }
        if op == "logout" { forget() }
        let started = clock.now
        let sentGeneration = generation
        do {
            let (bytes, response) = try await session.bytes(for: request)
            defer { bytes.task.cancel() }
            guard !closed, generation == sentGeneration else { return missing }
            guard let http = response as? HTTPURLResponse,
                  response.url == request.url else { return uncertain }
            let status = http.statusCode
            if status == 401 {
                forget()
                return missing
            }
            let limit = 3 * 1024 * 1024
            guard (200...599).contains(status), !(300...399).contains(status),
                  response.mimeType == "application/json",
                  response.expectedContentLength <= Int64(limit) else { return uncertain }
            let buffer = try await Self.read(bytes, limit: limit)
            guard !closed, generation == sentGeneration else { return missing }
            guard let object = try JSONSerialization.jsonObject(with: buffer) as? JSONObject else {
                return uncertain
            }
            if login {
                if status != 200 {
                    return .error(status, "Anmeldung fehlgeschlagen. Zugang oder Einmalcode prüfen.")
                }
                guard let key = object["device"] as? String,
                      key.utf8.count == 43,
                      key.utf8.allSatisfy({ Self.tokenAlphabet.contains($0) }),
                      let ttl = object["ttl"] as? Int, ttl == 3600 else { return uncertain }
                let end = started.advanced(by: .seconds(ttl))
                guard clock.now < end else { return missing }
                establish(key, until: end)
                return Reply(status: 200, body: ["connected": true, "ttl": ttl])
            }
            guard op == "logout" || connected else { return missing }
            guard object["device"] == nil, object["session"] == nil else { return uncertain }
            return Reply(status: status, body: object)
        } catch {
            return uncertain
        }
    }

    private static let tokenAlphabet = Set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_".utf8)
}

private final class NoRedirect: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest,
                    completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}
