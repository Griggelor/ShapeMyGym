import WebKit

/// Das gesamte Webfenster stammt aus dem signierten App-Paket.
/// Fremde Dokumente, Unterordner, URLs mit Parametern und Dateipfade bleiben gesperrt.
final class ClubFiles: NSObject, WKURLSchemeHandler {
    static let scheme = "shapemygymapp"
    static let index = URL(string: "shapemygymapp://local/index.html")!
    private static let types = [
        "js": "text/javascript", "css": "text/css", "svg": "image/svg+xml"
    ]

    private func local(_ url: URL) -> (String, String)? {
        if url == Self.index { return ("index.html", "text/html") }
        let name = url.lastPathComponent
        guard name.range(of: #"^[A-Za-z0-9_-][A-Za-z0-9_.-]*\.(js|css|svg)$"#,
                         options: .regularExpression) != nil,
              url.absoluteString == "shapemygymapp://local/static/" + name,
              let type = Self.types[url.pathExtension] else { return nil }
        return ("static/" + name, type)
    }

    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard task.request.httpMethod == "GET", let url = task.request.url,
              let (path, mime) = local(url),
              let folder = Bundle.main.resourceURL?.appendingPathComponent("Club", isDirectory: true),
              let bytes = try? Data(contentsOf: folder.appendingPathComponent(path)) else {
            task.didFailWithError(URLError(.resourceUnavailable))
            return
        }
        let response = URLResponse(url: url, mimeType: mime, expectedContentLength: bytes.count,
                                   textEncodingName: "utf-8")
        task.didReceive(response)
        task.didReceive(bytes)
        task.didFinish()
    }

    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {
        // Ausschließlich synchrone Lesevorgänge aus dem lokalen Bundle.
    }
}
