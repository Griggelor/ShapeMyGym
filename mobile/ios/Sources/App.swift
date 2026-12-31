import UIKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication,
                     configurationForConnecting session: UISceneSession,
                     options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let config = UISceneConfiguration(name: "ShapeMyGym", sessionRole: session.role)
        config.delegateClass = StudioScene.self
        return config
    }
}

final class StudioScene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private let cover = UIView()
    private let navigation = UINavigationController(rootViewController: StartScreen())

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession,
               options connectionOptions: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else { return }
        let main = UIWindow(windowScene: scene)
        main.rootViewController = navigation
        main.tintColor = .studio
        main.overrideUserInterfaceStyle = .light
        window = main
        main.makeKeyAndVisible()
        cover.backgroundColor = .mint
        cover.autoresizingMask = [.flexibleWidth, .flexibleHeight]
    }

    func sceneWillResignActive(_ scene: UIScene) {
        guard let window else { return }
        cover.frame = window.bounds
        window.addSubview(cover)
        (navigation.topViewController as? ClubScreen)?.coverTicket(true)
    }

    func sceneDidBecomeActive(_ scene: UIScene) {
        (navigation.topViewController as? ClubScreen)?.coverTicket(false)
        cover.removeFromSuperview()
    }

    func sceneDidEnterBackground(_ scene: UIScene) { leaveClub() }
    func sceneDidDisconnect(_ scene: UIScene) { leaveClub() }

    private func leaveClub() {
        (navigation.topViewController as? ClubScreen)?.leave()
    }
}

extension UIColor {
    static let studio = UIColor(red: 0.02, green: 0.29, blue: 0.25, alpha: 1)
    static let mint = UIColor(red: 0.92, green: 0.98, blue: 0.95, alpha: 1)
}
