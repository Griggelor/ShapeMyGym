import UIKit
import WebKit

final class ClubScreen: UIViewController, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
    private let connection: ManagerConnection?
    private var page: WKWebView?
    private let waiting = UIActivityIndicatorView(style: .large)
    private let share = ShareSheet()
    private var entered = false
    private var closed = false
    private var active = Set<Int>()
    private var starting: Task<Void, Never>?
    private var booted = false

    init(connection: ManagerConnection?) {
        self.connection = connection
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) { fatalError() }

    override func viewDidLoad() {
        super.viewDidLoad()
        title = connection == nil ? "Demo · offline" : "Lokaler Test"
        navigationItem.hidesBackButton = true
        navigationItem.leftBarButtonItem = UIBarButtonItem(
            title: "Beenden", style: .plain, target: self, action: #selector(leaveByUser)
        )
        view.backgroundColor = .mint
        waiting.translatesAutoresizingMaskIntoConstraints = false
        waiting.color = .studio
        view.addSubview(waiting)
        NSLayoutConstraint.activate([
            waiting.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            waiting.centerYAnchor.constraint(equalTo: view.centerYAnchor)
        ])
        waiting.startAnimating()
        connection?.onExpired = { [weak self] in self?.leave("Sitzung abgelaufen. Bitte erneut anmelden.") }
        // Zusätzlich zur CSP in index.html alle Web- und Dateiabrufe im WebView unterbinden.
        let rules = """
        [{"trigger":{"url-filter":"^https?:"},"action":{"type":"block"}},
         {"trigger":{"url-filter":"^wss?:"},"action":{"type":"block"}},
         {"trigger":{"url-filter":"^file:"},"action":{"type":"block"}},
         {"trigger":{"url-filter":"^ftp:"},"action":{"type":"block"}}]
        """
        WKContentRuleListStore.default().compileContentRuleList(
            forIdentifier: "ShapeMyGymLocalOnly1", encodedContentRuleList: rules
        ) { [weak self] list, _ in
            guard let self, !self.closed else { return }
            guard let list else { self.leave("Lokale Schutzregeln konnten nicht geladen werden."); return }
            self.start(list)
        }
        // Der erste Start umfasst Schutzregeln und den neuen WebKit-Prozess.
        watchStartup(seconds: 45, message: "Die lokale Ansicht konnte nicht geladen werden.")
    }

    private func watchStartup(seconds: UInt64, message: String) {
        starting?.cancel()
        starting = Task { [weak self] in
            do { try await Task.sleep(nanoseconds: seconds * 1_000_000_000) } catch { return }
            guard !Task.isCancelled, let self, !self.closed, !self.booted else { return }
            self.leave(message)
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        // Die lokale Seite kann sich schon vor didFinish angemeldet haben.
        guard webView === page, !closed, !booted, webView.url == ClubFiles.index else { return }
        watchStartup(seconds: 12, message: "App konnte nicht gestartet werden. Bitte Paket prüfen.")
    }

    private func start(_ rules: WKContentRuleList) {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        config.userContentController.add(rules)
        config.userContentController.add(self, name: "shapemygym")
        config.setURLSchemeHandler(ClubFiles(), forURLScheme: ClubFiles.scheme)
        let web = WKWebView(frame: .zero, configuration: config)
        web.allowsBackForwardNavigationGestures = false
        web.allowsLinkPreview = false
        web.navigationDelegate = self
        web.uiDelegate = self
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.scrollView.keyboardDismissMode = .interactive
        web.translatesAutoresizingMaskIntoConstraints = false
        view.insertSubview(web, belowSubview: waiting)
        let guide = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            web.leadingAnchor.constraint(equalTo: guide.leadingAnchor),
            web.trailingAnchor.constraint(equalTo: guide.trailingAnchor),
            web.topAnchor.constraint(equalTo: guide.topAnchor),
            web.bottomAnchor.constraint(equalTo: guide.bottomAnchor)
        ])
        page = web
        web.load(URLRequest(url: ClubFiles.index))
    }

    // Die Bildauswahl verwendet ein Dateifeld mit Systemdialog. Kein Kamera- oder Audiostream.
    func webView(_ webView: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin,
                 initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType,
                 decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        decisionHandler(.deny)
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard !entered, !closed, action.navigationType == .other,
              action.targetFrame?.isMainFrame == true, action.request.httpMethod == "GET",
              action.request.url == ClubFiles.index else {
            decisionHandler(.cancel)
            return
        }
        entered = true
        decisionHandler(.allow)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        leave("Ansicht unterbrochen. Bitte neu öffnen und den Stand prüfen.")
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!,
                 withError error: Error) {
        if (error as NSError).code != NSURLErrorCancelled { leave("App-Dateien nicht lesbar.") }
    }

    @objc private func leaveByUser() { leave() }

    func leave(_ message: String? = nil) {
        guard !closed else { return }
        closed = true
        starting?.cancel()
        connection?.close()
        page?.configuration.userContentController.removeScriptMessageHandler(forName: "shapemygym")
        page?.navigationDelegate = nil
        page?.uiDelegate = nil
        page?.stopLoading()
        page?.removeFromSuperview()
        page = nil
        presentedViewController?.dismiss(animated: false)
        if let message {
            (navigationController?.viewControllers.first as? StartScreen)?.showError(message)
        }
        navigationController?.popToRootViewController(animated: false)
    }

    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage) {
        guard !closed, message.name == "shapemygym", message.webView === page,
              message.frameInfo.isMainFrame, message.frameInfo.request.url == ClubFiles.index,
              page?.url == ClubFiles.index,
              let text = message.body as? String, text.utf8.count <= 12 * 1024 * 1024 + 4096,
              let envelope = try? JSONSerialization.jsonObject(with: Data(text.utf8)) as? JSONObject,
              let number = envelope["id"] as? NSNumber, CFGetTypeID(number) != CFBooleanGetTypeID(),
              let id = number as? Int, (1...2147483647).contains(id),
              active.insert(id).inserted else { return }
        guard active.count <= 16, envelope.count == 3, let op = envelope["op"] as? String,
              let body = envelope["body"] as? JSONObject else {
            respond(id, .error(400, "Anfrage prüfen."))
            return
        }
        switch op {
        case "boot" where body.isEmpty:
            booted = true
            starting?.cancel()
            waiting.stopAnimating()
            respond(id, Reply(status: 200, body: [
                "mode": connection == nil ? "demo" : "live",
                "connected": connection?.connected ?? false
            ]))
        case "exit" where body.isEmpty:
            leave()
        case "file":
            guard connection?.connected == true, let connection else {
                respond(id, .error(401, "Bitte erneut anmelden."))
                return
            }
            share.offer(body, from: self, permitted: connection.exportPermission()) { [weak self] reply in
                self?.respond(id, reply)
            }
        default:
            guard let connection, ManagerConnection.operations.contains(op) else {
                respond(id, .error(400, "Vorgang hier nicht verfügbar."))
                return
            }
            Task { [weak self] in
                let reply = await connection.send(op, body: body)
                self?.respond(id, reply)
            }
        }
    }

    private func respond(_ id: Int, _ reply: Reply) {
        guard !closed, active.remove(id) != nil else { return }
        // Nur dieses konstante Programm ausführen. Die Werte bleiben typisierte Argumente.
        page?.callAsyncJavaScript(
            "window.shapemygymNativeResult(requestID, statusCode, payload)",
            arguments: ["requestID": id, "statusCode": reply.status, "payload": reply.body],
            in: nil, in: .page, completionHandler: nil
        )
    }

    func coverTicket(_ hidden: Bool) {
        page?.callAsyncJavaScript(
            "if (window.shapemygymNativeLifecycle) window.shapemygymNativeLifecycle(eventName)",
            arguments: ["eventName": hidden ? "pause" : "resume"],
            in: nil, in: .page, completionHandler: nil
        )
    }
}
