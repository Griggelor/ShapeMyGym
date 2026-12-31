import XCTest

/// Läuft im iOS-Simulator ohne laufenden Manager, Konto oder Testzertifikat.
final class ClubUITests: XCTestCase {
    private func start() -> XCUIApplication {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launch()
        XCTAssertTrue(app.buttons["demo-start"].waitForExistence(timeout: 10))
        return app
    }

    private func tap(_ element: XCUIElement, in container: XCUIElement) {
        XCTAssertTrue(element.waitForExistence(timeout: 8))
        for _ in 0..<4 {
            if element.isHittable {
                element.tap()
                return
            }
            if element.frame.midY < container.frame.midY { container.swipeDown() }
            else { container.swipeUp() }
        }
        XCTAssertTrue(element.isHittable)
        element.tap()
    }

    private func openDemo(_ app: XCUIApplication) {
        tap(app.buttons["demo-start"], in: app)
        let marker = app.webViews.staticTexts.matching(
            NSPredicate(format: "label CONTAINS[c] %@", "Offline-Demo")
        ).firstMatch
        // Bei der ersten Demo startet zusätzlich der WebKit-Prozess im Simulator.
        XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout: 20))
        guard marker.waitForExistence(timeout: 60) else {
            let failure = app.staticTexts["port-warning"]
            if failure.exists {
                XCTFail("Demo wurde vor der Anzeige beendet. " + failure.label)
            } else {
                XCTFail("Die Webansicht zeigt die Offline-Kennzeichnung nicht an.")
            }
            return
        }
    }

    private func openLocal(_ port: String, in app: XCUIApplication) {
        let field = app.textFields["app-port"]
        tap(field, in: app)
        field.typeText(port)
        XCTAssertEqual(field.value as? String, port)
        let done = app.buttons["Fertig"]
        if done.exists && done.isHittable { done.tap() }
        tap(app.buttons["local-test"], in: app)
    }

    func testBundleReopensWithoutManager() {
        let app = start()
        openDemo(app)
        app.navigationBars.buttons["Beenden"].tap()
        XCTAssertTrue(app.buttons["demo-start"].waitForExistence(timeout: 5))
        openDemo(app)
    }

    func testHintPreviewWithoutCameraPermission() {
        let app = start()
        openDemo(app)
        let page = app.webViews.firstMatch
        tap(page.buttons["Hinweis"], in: page)
        let preview = page.images["Vorschau des ausgewählten Bildes"]
        XCTAssertFalse(preview.exists)
        tap(page.buttons["Beispielbild testen"], in: page)
        XCTAssertTrue(preview.waitForExistence(timeout: 5))
        tap(page.buttons["Entfernen"], in: page)
        XCTAssertTrue(page.staticTexts["Foto entfernt."].waitForExistence(timeout: 5))
        XCTAssertFalse(preview.exists)
    }

    func testInvalidPortStaysOnStartScreen() {
        for port in ["443", "1023", "65536"] {
            let app = start()
            openLocal(port, in: app)
            let warning = app.staticTexts["port-warning"]
            XCTAssertTrue(warning.waitForExistence(timeout: 5))
            XCTAssertEqual(warning.label, "Bitte den App-Port von 1024 bis 65535 eingeben.")
            XCTAssertFalse(app.webViews.firstMatch.exists)
            app.terminate()
        }
    }

    func testLocalFormClosesOnBackground() {
        let lower = start()
        openLocal("1024", in: lower)
        XCTAssertTrue(lower.webViews.staticTexts["Mitglied anmelden"].waitForExistence(timeout: 15))
        lower.navigationBars.buttons["Beenden"].tap()
        XCTAssertTrue(lower.buttons["demo-start"].waitForExistence(timeout: 5))
        XCTAssertFalse(lower.webViews.firstMatch.exists)
        lower.terminate()

        let app = start()
        openLocal("65535", in: app)
        XCTAssertTrue(app.webViews.staticTexts["Mitglied anmelden"].waitForExistence(timeout: 15))
        XCUIDevice.shared.press(.home)
        XCTAssertTrue(app.wait(for: .runningBackground, timeout: 5) || app.state == .runningBackgroundSuspended)
        app.activate()
        XCTAssertTrue(app.buttons["demo-start"].waitForExistence(timeout: 5))
        XCTAssertEqual(app.textFields["app-port"].value as? String, "65535")
        XCTAssertFalse(app.staticTexts["port-warning"].exists)
        XCTAssertFalse(app.webViews.firstMatch.exists)
        openDemo(app)
    }
}
