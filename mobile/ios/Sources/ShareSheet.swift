import UIKit
import UniformTypeIdentifiers

/// Stellt die Bytes nur nach einer Bestätigung bereit. Keine Arbeitsdatei im App-Verzeichnis.
@MainActor
final class ShareSheet {
    func offer(_ body: JSONObject, from owner: UIViewController,
               permitted: @escaping @MainActor () -> Bool, complete: @escaping (Reply) -> Void) {
        guard permitted(), owner.presentedViewController == nil,
              owner.view.window?.windowScene?.activationState == .foregroundActive,
              body.count == 2, let kind = body["kind"] as? String,
              kind == "ics" || kind == "json",
              let type = UTType(filenameExtension: kind),
              let text = body["text"] as? String, !text.isEmpty,
              text.utf8.count <= 2 * 1024 * 1024 else {
            complete(.error(400, "Freigabe nicht möglich. Bitte Datei und Größe prüfen."))
            return
        }
        let name = kind == "ics" ? "ShapeMyGym-Termin.ics" : "ShapeMyGym-Daten.json"
        let alert = UIAlertController(
            title: "\(name) teilen?",
            message: "Die Datei kann persönliche Angaben enthalten. Wähle nur einen vertrauten Speicherort oder Empfänger.",
            preferredStyle: .alert
        )
        alert.addAction(UIAlertAction(title: "Abbrechen", style: .cancel) { _ in
            complete(.error(409, "Freigabe abgebrochen."))
        })
        alert.addAction(UIAlertAction(title: "Freigabe öffnen", style: .default) { [weak owner] _ in
            guard permitted(), let owner, owner.view.window?.windowScene?.activationState == .foregroundActive else {
                complete(.error(409, "Freigabe abgebrochen."))
                return
            }
            let item = NSItemProvider()
            item.suggestedName = name
            let data = Data(text.utf8)
            item.registerDataRepresentation(forTypeIdentifier: type.identifier,
                                            visibility: .all) { deliver in
                deliver(data, nil)
                return nil
            }
            let configuration = UIActivityItemsConfiguration(itemProviders: [item])
            let sheet = UIActivityViewController(activityItemsConfiguration: configuration)
            if let popover = sheet.popoverPresentationController {
                popover.sourceView = owner.view
                popover.sourceRect = CGRect(x: owner.view.bounds.midX, y: owner.view.bounds.midY,
                                            width: 1, height: 1)
                popover.permittedArrowDirections = []
            }
            owner.present(sheet, animated: true) {
                complete(Reply(status: 200, body: ["ok": true]))
            }
        })
        owner.present(alert, animated: true)
    }
}
