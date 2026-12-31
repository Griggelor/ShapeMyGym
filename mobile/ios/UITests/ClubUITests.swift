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

    private func openDemo(_ app: XCUIApplication) {
        app.buttons["demo-start"].tap()
        let marker = app.webViews.staticTexts.matching(
            NSPredicate(format: "label CONTAINS[c] %@", "Offline-Demo")
        ).firstMatch
        XCTAssertTrue(marker.waitForExistence(timeout: 15))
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
        let hint = page.buttons["Hinweis"]
        XCTAssertTrue(hint.waitForExistence(timeout: 5))
        hint.tap()
        let sample = page.buttons["Beispielbild testen"]
        XCTAssertTrue(sample.waitForExistence(timeout: 5))
        if !sample.isHittable { page.swipeUp() }
        sample.tap()
        let remove = page.buttons["Entfernen"]
        XCTAssertTrue(remove.waitForExistence(timeout: 5))
        remove.tap()
        XCTAssertTrue(page.staticTexts["Foto entfernt."].waitForExistence(timeout: 5))
    }

    func testInvalidPortStaysOnStartScreen() {
        let app = start()
        let field = app.textFields["app-port"]
        if !field.isHittable { app.swipeUp() }
        field.tap()
        field.typeText("443")
        if app.buttons["Fertig"].exists { app.buttons["Fertig"].tap() }
        if !app.buttons["local-test"].isHittable { app.swipeUp() }
        app.buttons["local-test"].tap()
        XCTAssertTrue(app.staticTexts["port-warning"].waitForExistence(timeout: 3))
        XCTAssertFalse(app.webViews.firstMatch.exists)
    }

    func testLocalFormClosesOnBackground() {
        let app = start()
        let field = app.textFields["app-port"]
        if !field.isHittable { app.swipeUp() }
        field.tap()
        field.typeText("65535")
        if app.buttons["Fertig"].exists { app.buttons["Fertig"].tap() }
        if !app.buttons["local-test"].isHittable { app.swipeUp() }
        app.buttons["local-test"].tap()
        XCTAssertTrue(app.webViews.staticTexts["Mitglied anmelden"].waitForExistence(timeout: 15))
        XCUIDevice.shared.press(.home)
        XCTAssertTrue(app.wait(for: .runningBackground, timeout: 5) || app.state == .runningBackgroundSuspended)
        app.activate()
        XCTAssertTrue(app.buttons["demo-start"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.webViews.firstMatch.exists)
    }
}
