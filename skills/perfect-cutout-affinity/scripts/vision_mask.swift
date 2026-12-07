// vision_mask: Apple Vision subject lifting (the same engine as "Lift Subject" in Photos).
// Usage: vision_mask <image> <out_prefix>
// Build (macOS 14+, Xcode command line tools):  swiftc -O vision_mask.swift -o vision_mask
// cutout_plus.py --model vision looks for the built binary next to itself.
// Writes <out_prefix>_all.png (all subjects) and <out_prefix>_<n>.png (one per subject instance),
// soft 8-bit masks at full image resolution. Built into macOS 14+, free, runs offline.
import Foundation
import Vision
import CoreImage
import ImageIO
import UniformTypeIdentifiers

func save(_ buffer: CVPixelBuffer, _ path: String) {
    let ci = CIImage(cvPixelBuffer: buffer)
    let ctx = CIContext()
    let gray = CGColorSpaceCreateDeviceGray()
    guard let cg = ctx.createCGImage(ci, from: ci.extent, format: .L8, colorSpace: gray),
          let dest = CGImageDestinationCreateWithURL(URL(fileURLWithPath: path) as CFURL,
                                                     UTType.png.identifier as CFString, 1, nil)
    else { fputs("cannot write \(path)\n", stderr); exit(1) }
    CGImageDestinationAddImage(dest, cg, nil)
    CGImageDestinationFinalize(dest)
}

let args = CommandLine.arguments
guard args.count == 3 else { fputs("usage: vision_mask <image> <out_prefix>\n", stderr); exit(2) }
let handler = VNImageRequestHandler(url: URL(fileURLWithPath: args[1]))
let request = VNGenerateForegroundInstanceMaskRequest()
do { try handler.perform([request]) } catch { fputs("vision error: \(error)\n", stderr); exit(1) }
guard let obs = request.results?.first else { print("instances 0"); exit(0) }
let all = try obs.generateScaledMaskForImage(forInstances: obs.allInstances, from: handler)
save(all, "\(args[2])_all.png")
for i in obs.allInstances {
    let m = try obs.generateScaledMaskForImage(forInstances: IndexSet(integer: i), from: handler)
    save(m, "\(args[2])_\(i).png")
}
print("instances \(obs.allInstances.count)")
