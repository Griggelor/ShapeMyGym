import UIKit

final class StartScreen: UIViewController {
    private let portField = UITextField()
    private let errorLabel = UILabel()

    override func viewDidLoad() {
        super.viewDidLoad()
        navigationItem.backButtonTitle = "Start"
        view.backgroundColor = .mint
        let scroll = UIScrollView()
        scroll.keyboardDismissMode = .interactive
        let stack = UIStackView()
        stack.axis = .vertical
        stack.spacing = 14
        scroll.translatesAutoresizingMaskIntoConstraints = false
        stack.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(scroll)
        scroll.addSubview(stack)

        let guide = view.safeAreaLayoutGuide
        let width = stack.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor, constant: -48)
        width.priority = .defaultHigh
        NSLayoutConstraint.activate([
            scroll.topAnchor.constraint(equalTo: guide.topAnchor),
            scroll.leadingAnchor.constraint(equalTo: guide.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: guide.trailingAnchor),
            scroll.bottomAnchor.constraint(equalTo: view.keyboardLayoutGuide.topAnchor),
            stack.topAnchor.constraint(equalTo: scroll.contentLayoutGuide.topAnchor, constant: 20),
            stack.bottomAnchor.constraint(equalTo: scroll.contentLayoutGuide.bottomAnchor, constant: -36),
            stack.centerXAnchor.constraint(equalTo: scroll.frameLayoutGuide.centerXAnchor),
            scroll.contentLayoutGuide.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor),
            stack.widthAnchor.constraint(lessThanOrEqualToConstant: 470), width
        ])

        func label(_ text: String, _ style: UIFont.TextStyle) -> UILabel {
            let item = UILabel()
            item.text = text
            item.numberOfLines = 0
            item.textColor = .studio
            item.font = .preferredFont(forTextStyle: style)
            item.adjustsFontForContentSizeCategory = true
            return item
        }
        let brand = UIImageView(image: UIImage(named: "ClubMark"))
        brand.contentMode = .left
        brand.isAccessibilityElement = false
        brand.heightAnchor.constraint(equalToConstant: 76).isActive = true
        stack.addArrangedSubview(brand)
        let heading = label("ShapeMyGym", .largeTitle)
        heading.accessibilityTraits = .header
        stack.addArrangedSubview(heading)
        stack.addArrangedSubview(label("Mitglieder-App · Testversion", .headline))
        stack.addArrangedSubview(label("Erkunde dein Studio mit Beispieldaten. Die Demo läuft vollständig auf diesem Gerät.", .body))
        let demo = action("Demo starten", "play.fill", #selector(openDemo))
        demo.accessibilityIdentifier = "demo-start"
        stack.addArrangedSubview(demo)
        stack.setCustomSpacing(32, after: demo)

        let lab = label("Lokaler Test", .title2)
        lab.accessibilityTraits = .header
        stack.addArrangedSubview(lab)
        stack.addArrangedSubview(label("Für den App-Dienst auf diesem Rechner. Nur Testdaten verwenden. Die Sitzung endet beim Wechsel in den Hintergrund.", .body))
        stack.addArrangedSubview(label("HTTPS · 127.0.0.1", .headline))
        portField.borderStyle = .roundedRect
        portField.font = .preferredFont(forTextStyle: .body)
        portField.adjustsFontForContentSizeCategory = true
        portField.keyboardType = .numberPad
        portField.autocorrectionType = .no
        portField.spellCheckingType = .no
        portField.accessibilityIdentifier = "app-port"
        portField.placeholder = "Port aus dem Manager"
        portField.accessibilityLabel = "Port aus dem Manager"
        portField.clearButtonMode = .whileEditing
        portField.heightAnchor.constraint(greaterThanOrEqualToConstant: 48).isActive = true
        stack.addArrangedSubview(portField)
        errorLabel.accessibilityIdentifier = "port-warning"
        errorLabel.isHidden = true
        errorLabel.textColor = .systemRed
        errorLabel.font = .preferredFont(forTextStyle: .body)
        errorLabel.numberOfLines = 0
        stack.addArrangedSubview(errorLabel)
        let local = action("Lokalen Test öffnen", "lock.fill", #selector(openLocal), quiet: true)
        local.accessibilityIdentifier = "local-test"
        stack.addArrangedSubview(local)
        stack.addArrangedSubview(label("Auf einem iPhone verweist diese Adresse auf das iPhone selbst. Für die Kopplung am Mac den iOS-Simulator verwenden.", .footnote))
        let toolbar = UIToolbar()
        toolbar.items = [
            UIBarButtonItem(barButtonSystemItem: .flexibleSpace, target: nil, action: nil),
            UIBarButtonItem(title: "Fertig", style: .done, target: self, action: #selector(hideKeyboard))
        ]
        toolbar.sizeToFit()
        portField.inputAccessoryView = toolbar
    }

    private func action(_ title: String, _ image: String, _ selector: Selector, quiet: Bool = false) -> UIButton {
        var config: UIButton.Configuration = quiet ? .tinted() : .filled()
        config.image = UIImage(systemName: image)
        config.imagePadding = 12
        config.title = title
        config.titleLineBreakMode = .byWordWrapping
        config.buttonSize = .large
        config.cornerStyle = .large
        config.baseBackgroundColor = .studio
        config.baseForegroundColor = quiet ? .studio : .white
        let button = UIButton(configuration: config)
        button.addTarget(self, action: selector, for: .touchUpInside)
        button.heightAnchor.constraint(greaterThanOrEqualToConstant: 52).isActive = true
        return button
    }

    @objc private func hideKeyboard() { view.endEditing(true) }
    @objc private func openDemo() { open(nil) }
    @objc private func openLocal() {
        guard let value = portField.text, (4...5).contains(value.utf8.count),
              value.utf8.allSatisfy({ (48...57).contains($0) }),
              let port = Int(value), String(port) == value, let api = ManagerConnection(port: port) else {
            showError("Bitte den App-Port von 1024 bis 65535 eingeben.")
            return
        }
        open(api)
    }

    func showError(_ message: String) {
        errorLabel.text = message
        errorLabel.isHidden = false
        UIAccessibility.post(notification: .announcement, argument: message)
    }

    private func open(_ api: ManagerConnection?) {
        guard navigationController?.topViewController === self else { return }
        hideKeyboard()
        errorLabel.isHidden = true
        navigationController?.pushViewController(ClubScreen(connection: api), animated: true)
    }
}
