// page_runner PAGE SHOT STEP.js... : runs each step as an async function body in PAGE, reloading between steps,
// with a stub agterm bridge whose calls are kept in window.sent. Prints one JSON line per step.
import WebKit

// agterm serves a page from an insecure context, where crypto.randomUUID does not exist
let stub = "delete Crypto.prototype.randomUUID;window.sent=[];window.agterm={request:(name,body)=>{window.sent.push([name,body]);return Promise.resolve({})}};"

final class Runner: NSObject, WKNavigationDelegate {
    let steps: [String], shot: String, view: WKWebView, window: NSWindow
    var next = 0
    init(page: String, shot: String, steps: [String]) {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.userContentController.addUserScript(
            WKUserScript(source: stub, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        let frame = NSRect(x: 0, y: 0, width: 1100, height: 800)
        view = WKWebView(frame: frame, configuration: config)
        window = NSWindow(contentRect: frame, styleMask: .borderless, backing: .buffered, defer: false)
        window.contentView = view
        self.steps = steps; self.shot = shot
        super.init()
        view.navigationDelegate = self
        let url = URL(fileURLWithPath: page)
        view.loadFileURL(url, allowingReadAccessTo: url)
    }
    func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
        view.callAsyncJavaScript(steps[next], arguments: [:], in: nil, in: .page) { result in
            switch result {
            case .success(let value): print(value)
            case .failure(let error): print("{\"failed\":\"\((error as NSError).userInfo["WKJavaScriptExceptionMessage"] ?? error)\"}"); exit(1)
            }
            self.next += 1
            if self.next < self.steps.count { self.view.reload(); return }
            view.takeSnapshot(with: nil) { image, _ in
                if let tiff = image?.tiffRepresentation, let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]) {
                    try? png.write(to: URL(fileURLWithPath: self.shot))
                }
                exit(0)
            }
        }
    }
}

let args = CommandLine.arguments
let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let runner = Runner(page: args[1], shot: args[2], steps: args[3...].map { try! String(contentsOfFile: $0, encoding: .utf8) })
DispatchQueue.main.asyncAfter(deadline: .now() + 30) { print("{\"failed\":\"timeout\"}"); exit(1) }
app.run()
