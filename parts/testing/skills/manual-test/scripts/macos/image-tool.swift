// image-tool: read pixels, crop, stack and sample a recording — what a screenshot is for.
//
//   swiftc -O image-tool.swift -o <repo>/.build/driver/image-tool
//   image-tool px <png> x,y [x,y ...]                     rgb at each pixel
//   image-tool column <png> <x> <y0> <y1> <step>          red channel down a column, one line
//   image-tool crop <png> <out.png> <w> <h>               the top-left w x h
//   image-tool stack <out.png> <png> [png ...]            the images on top of each other
//   image-tool frames <mov> <from> <to> <step> <dir> [x,y ...]   a PNG per frame and the rgb at each point
import AVFoundation
import AppKit

let a = Array(CommandLine.arguments.dropFirst())
func rep(_ path: String) -> NSBitmapImageRep { NSBitmapImageRep(data: NSImage(contentsOfFile: path)!.tiffRepresentation!)! }
func rgb(_ r: NSBitmapImageRep, _ x: Int, _ y: Int) -> String {
    let c = r.colorAt(x: x, y: y)!
    return "\(Int(c.redComponent * 255)),\(Int(c.greenComponent * 255)),\(Int(c.blueComponent * 255))"
}
func write(_ r: NSBitmapImageRep, _ path: String) { try! r.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: path)) }

switch a.first {
case "px":
    let r = rep(a[1])
    for p in a.dropFirst(2) { let xy = p.split(separator: ",").map { Int($0)! }; print("\(p): \(rgb(r, xy[0], xy[1]))") }
case "column":
    let r = rep(a[1]); let x = Int(a[2])!, y0 = Int(a[3])!, y1 = Int(a[4])!, step = Int(a[5])!
    print(stride(from: y0, through: y1, by: step).map { "\($0):\(Int(r.colorAt(x: x, y: $0)!.redComponent * 255))" }.joined(separator: " "))
case "crop":
    let r = rep(a[1]); let cg = r.cgImage!.cropping(to: CGRect(x: 0, y: 0, width: min(Int(a[3])!, r.pixelsWide), height: min(Int(a[4])!, r.pixelsHigh)))!
    write(NSBitmapImageRep(cgImage: cg), a[2])
case "stack":
    let images = a.dropFirst(2).map { NSImage(contentsOfFile: $0)! }
    let w = Int(images[0].size.width), h = Int(images[0].size.height)
    let out = NSImage(size: NSSize(width: w, height: h * images.count))
    out.lockFocus()
    for (i, image) in images.enumerated() { image.draw(in: NSRect(x: 0, y: (images.count - 1 - i) * h, width: w, height: h)) }
    out.unlockFocus()
    write(NSBitmapImageRep(data: out.tiffRepresentation!)!, a[1])
case "frames":
    let asset = AVURLAsset(url: URL(fileURLWithPath: a[1]))
    let gen = AVAssetImageGenerator(asset: asset); gen.requestedTimeToleranceBefore = .zero; gen.requestedTimeToleranceAfter = .zero
    let from = Double(a[2])!, to = Double(a[3])!, step = Double(a[4])!, dir = a[5]
    let points = a.dropFirst(6).map { $0.split(separator: ",").map { Int($0)! } }
    var t = from, i = 0
    while t <= to {
        if let cg = try? gen.copyCGImage(at: CMTime(seconds: t, preferredTimescale: 600), actualTime: nil) {
            let r = NSBitmapImageRep(cgImage: cg)
            write(r, String(format: "%@/frame%03d.png", dir, i))
            print(String(format: "%.2f", t), points.map { rgb(r, $0[0], $0[1]) }.joined(separator: " "))
        }
        t += step; i += 1
    }
default:
    print("usage: image-tool px|column|crop|stack|frames ..."); exit(2)
}
