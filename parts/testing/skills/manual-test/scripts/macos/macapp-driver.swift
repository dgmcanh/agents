// macapp-driver: a trusted pointer and window hand for a macOS app under test.
//
//   swiftc -O macapp-driver.swift -o <repo>/.build/driver/macapp-driver
//   macapp-driver <app> check                 trust state; asks for Accessibility when missing
//   macapp-driver <app> windows               id, size and origin of every window the app owns
//   macapp-driver <app> fullscreen on|off     the first window, through the accessibility API
//   macapp-driver <app> hover                 pointer to the top of the app's screen, held, then into the toolbar row
//   macapp-driver <app> move <x> <y>          pointer to a point, in screen points from the top left
//   macapp-driver <app> click <x> <y>         a left click there
//   macapp-driver <app> rightclick <x> <y>    a right click there, for a context menu
//   macapp-driver <app> dblclick <x> <y>      a double click there
//   macapp-driver <app> place <x> <y>         the first window's top-left corner, through the accessibility API
//   macapp-driver <app> drag <x1> <y1> <x2> <y2>  a left press at the first point, moved in steps to the second, released
//   macapp-driver <app> key <code> [shift] [cmd]  a key press by virtual key code (Tab 48, Escape 53), to the focused app
//   macapp-driver <app> scroll <x> <y> <lines>    a wheel scroll at a point, positive lines down
//
// Every pointer event comes from a HID-state event source with real deltas. macOS delivers them
// to the app only when this binary holds the Accessibility grant; without it the cursor moves and
// nothing under it reacts.
import AppKit
import ApplicationServices
import CoreGraphics
import Foundation

let args = Array(CommandLine.arguments.dropFirst())
guard args.count >= 2 else {
    print("usage: macapp-driver <app> check|windows|fullscreen on|off|hover|move x y|click x y|rightclick x y|dblclick x y|place x y|drag x1 y1 x2 y2|key code [shift] [cmd]|scroll x y lines"); exit(2)
}
let app = args[0], command = args[1]

func windows() -> [(id: Int, frame: CGRect)] {
    let list = CGWindowListCopyWindowInfo([.optionAll], kCGNullWindowID) as! [[String: Any]]
    return list.compactMap { w in
        guard (w[kCGWindowOwnerName as String] as? String) == app,
              let b = w[kCGWindowBounds as String] as? [String: CGFloat],
              let id = w[kCGWindowNumber as String] as? Int else { return nil }
        return (id, CGRect(x: b["X"]!, y: b["Y"]!, width: b["Width"]!, height: b["Height"]!))
    }
}
func mainWindow() -> CGRect? {
    windows().filter { $0.frame.height > 300 }.max { $0.frame.width * $0.frame.height < $1.frame.width * $1.frame.height }?.frame
}
let source = CGEventSource(stateID: .hidSystemState)
var last = CGPoint.zero
func move(_ p: CGPoint) {
    let e = CGEvent(mouseEventSource: source, mouseType: .mouseMoved, mouseCursorPosition: p, mouseButton: .left)
    e?.setIntegerValueField(.mouseEventDeltaX, value: Int64(p.x - last.x))
    e?.setIntegerValueField(.mouseEventDeltaY, value: Int64(p.y - last.y))
    e?.post(tap: .cghidEventTap)
    last = p
}
func point(_ i: Int) -> CGPoint { CGPoint(x: Double(args[i])!, y: Double(args[i + 1])!) }

switch command {
case "check":
    let options = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary
    print("trusted=\(AXIsProcessTrustedWithOptions(options))")
case "windows":
    for w in windows() { print("\(w.id) \(Int(w.frame.width))x\(Int(w.frame.height)) @\(Int(w.frame.minX)),\(Int(w.frame.minY))") }
case "fullscreen", "place":
    guard AXIsProcessTrusted() else { print("not trusted: run `check` and grant Accessibility"); exit(1) }
    guard let running = NSWorkspace.shared.runningApplications.first(where: { $0.localizedName == app }) else { print("\(app) is not running"); exit(1) }
    let element = AXUIElementCreateApplication(running.processIdentifier)
    var value: AnyObject?
    guard AXUIElementCopyAttributeValue(element, kAXWindowsAttribute as CFString, &value) == .success,
          let first = (value as? [AXUIElement])?.first else { print("no window"); exit(1) }
    if command == "fullscreen" {
        let on = args[2] == "on"
        let result = AXUIElementSetAttributeValue(first, "AXFullScreen" as CFString, (on ? kCFBooleanTrue : kCFBooleanFalse) as CFTypeRef)
        print("fullscreen \(args[2]): \(result == .success ? "ok" : "failed \(result.rawValue)")")
    } else {
        var origin = point(2)
        let result = AXUIElementSetAttributeValue(first, kAXPositionAttribute as CFString, AXValueCreate(.cgPoint, &origin)!)
        print("place \(origin): \(result == .success ? "ok" : "failed \(result.rawValue)")")
    }
case "dblclick":
    let p = point(2)
    last = p; CGWarpMouseCursorPosition(p); usleep(100_000); move(p); usleep(100_000)
    for state in [1, 2] as [Int64] {
        for type in [CGEventType.leftMouseDown, .leftMouseUp] {
            let e = CGEvent(mouseEventSource: source, mouseType: type, mouseCursorPosition: p, mouseButton: .left)
            e?.setIntegerValueField(.mouseEventClickState, value: state)
            e?.post(tap: .cghidEventTap); usleep(60_000)
        }
        usleep(80_000)
    }
    print("double clicked \(p)")
case "hover":
    guard let main = mainWindow() else { print("no \(app) window"); exit(1) }
    let x = main.midX
    let screen = NSScreen.screens.first { NSPointInRect(NSPoint(x: main.midX, y: NSScreen.screens[0].frame.height - main.midY), $0.frame) } ?? NSScreen.screens[0]
    let top = NSScreen.screens[0].frame.height - screen.frame.maxY   // CG space, top left origin
    print("trusted=\(AXIsProcessTrusted()) main=\(main) top=\(top)")
    last = CGPoint(x: x, y: top + 300); CGWarpMouseCursorPosition(last); usleep(300_000)
    for step in 0...30 { move(CGPoint(x: x, y: top + 300 - CGFloat(step) * 10)); usleep(16_000) }
    for i in 0...50 { move(CGPoint(x: x + CGFloat(i % 2), y: top)); usleep(50_000) }          // 2.5s against the top edge
    print("held at top")
    for i in 0...30 { move(CGPoint(x: x + 200 + CGFloat(i % 2), y: top + 50)); usleep(50_000) } // 1.5s in the toolbar row
    print("held in row")
    for step in 0...30 { move(CGPoint(x: x, y: top + 50 + CGFloat(step) * 12)); usleep(16_000) }
    print("left")
case "move":
    last = point(2); CGWarpMouseCursorPosition(last); usleep(100_000); move(point(2)); print("moved to \(last)")
case "click":
    let p = point(2)
    last = p; CGWarpMouseCursorPosition(p); usleep(100_000); move(p); usleep(100_000)
    CGEvent(mouseEventSource: source, mouseType: .leftMouseDown, mouseCursorPosition: p, mouseButton: .left)?.post(tap: .cghidEventTap); usleep(80_000)
    CGEvent(mouseEventSource: source, mouseType: .leftMouseUp, mouseCursorPosition: p, mouseButton: .left)?.post(tap: .cghidEventTap)
    print("clicked \(p)")
case "rightclick":
    let p = point(2)
    last = p; CGWarpMouseCursorPosition(p); usleep(100_000); move(p); usleep(100_000)
    CGEvent(mouseEventSource: source, mouseType: .rightMouseDown, mouseCursorPosition: p, mouseButton: .right)?.post(tap: .cghidEventTap); usleep(80_000)
    CGEvent(mouseEventSource: source, mouseType: .rightMouseUp, mouseCursorPosition: p, mouseButton: .right)?.post(tap: .cghidEventTap)
    print("right clicked \(p)")
case "drag":
    let from = point(2), to = point(4)
    last = from; CGWarpMouseCursorPosition(from); usleep(100_000); move(from); usleep(100_000)
    CGEvent(mouseEventSource: source, mouseType: .leftMouseDown, mouseCursorPosition: from, mouseButton: .left)?.post(tap: .cghidEventTap); usleep(150_000)
    for step in 1...20 {
        let t = CGFloat(step) / 20
        let p = CGPoint(x: from.x + (to.x - from.x) * t, y: from.y + (to.y - from.y) * t)
        let e = CGEvent(mouseEventSource: source, mouseType: .leftMouseDragged, mouseCursorPosition: p, mouseButton: .left)
        e?.setIntegerValueField(.mouseEventDeltaX, value: Int64(p.x - last.x))
        e?.setIntegerValueField(.mouseEventDeltaY, value: Int64(p.y - last.y))
        e?.post(tap: .cghidEventTap); last = p; usleep(16_000)
    }
    usleep(100_000)
    CGEvent(mouseEventSource: source, mouseType: .leftMouseUp, mouseCursorPosition: to, mouseButton: .left)?.post(tap: .cghidEventTap)
    print("dragged \(from) to \(to)")
case "scroll":
    let p = point(2), lines = Int32(args[4])!
    last = p; CGWarpMouseCursorPosition(p); usleep(100_000); move(p); usleep(100_000)
    for _ in 0..<abs(lines) {
        let e = CGEvent(scrollWheelEvent2Source: source, units: .line, wheelCount: 1, wheel1: lines > 0 ? -1 : 1, wheel2: 0, wheel3: 0)
        e?.location = p
        e?.post(tap: .cghidEventTap)
        usleep(16_000)
    }
    print("scrolled \(lines) at \(p)")
case "key":
    let code = CGKeyCode(args[2])!
    var flags: CGEventFlags = []
    if args.contains("shift") { flags.insert(.maskShift) }
    if args.contains("cmd") { flags.insert(.maskCommand) }
    for down in [true, false] {
        let e = CGEvent(keyboardEventSource: source, virtualKey: code, keyDown: down)
        e?.flags = flags
        e?.post(tap: .cghidEventTap); usleep(60_000)
    }
    print("key \(code) \(flags.rawValue)")
default:
    print("unknown command \(command)"); exit(2)
}
