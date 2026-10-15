// Person matte for every frame of a video, using the Mac's built-in Vision person
// segmentation. Output is a black/white video the same size and timing as the input:
// white = person. matte.py turns it into a cut-out (alpha) or a portrait-mode blur.
//
//   person_matte <in.mp4> <matte.mp4> [fast|balanced|accurate]
//
// setup.sh compiles this to ~/.talking-head-edit/bin/person_matte.
// Input must have no rotation metadata (cut.py output is fine).
import AVFoundation
import CoreImage
import Foundation
import Vision

func fail(_ m: String) -> Never {
    FileHandle.standardError.write((m + "\n").data(using: .utf8)!)
    exit(1)
}

let args = CommandLine.arguments
guard args.count >= 3 else { fail("usage: person_matte <in.mp4> <matte.mp4> [fast|balanced|accurate]") }
let quality: VNGeneratePersonSegmentationRequest.QualityLevel =
    args.count > 3 ? (args[3] == "fast" ? .fast : args[3] == "accurate" ? .accurate : .balanced) : .balanced

let asset = AVURLAsset(url: URL(fileURLWithPath: args[1]))
guard let track = asset.tracks(withMediaType: .video).first else { fail("no video track") }
if track.preferredTransform != .identity { fail("video has rotation metadata: run it through cut.py first") }
let w = Int(track.naturalSize.width), h = Int(track.naturalSize.height)
let total = max(1, Int(Double(track.nominalFrameRate) * CMTimeGetSeconds(asset.duration)))

let reader = try! AVAssetReader(asset: asset)
let readOut = AVAssetReaderTrackOutput(track: track, outputSettings:
    [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
readOut.alwaysCopiesSampleData = false
reader.add(readOut)

let outURL = URL(fileURLWithPath: args[2])
try? FileManager.default.removeItem(at: outURL)
let writer = try! AVAssetWriter(outputURL: outURL, fileType: .mp4)
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
    AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h,
    AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 12_000_000]])
input.expectsMediaDataInRealTime = false
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
    kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
    kCVPixelBufferWidthKey as String: w, kCVPixelBufferHeightKey as String: h])
writer.add(input)
reader.startReading()
writer.startWriting()

let request = VNGeneratePersonSegmentationRequest()
request.qualityLevel = quality
request.outputPixelFormat = kCVPixelFormatType_OneComponent8
let handler = VNSequenceRequestHandler()
let ctx = CIContext()
var n = 0, started = false, last: CIImage? = nil

while let sample = readOut.copyNextSampleBuffer() {
    autoreleasepool {
        guard let frame = CMSampleBufferGetImageBuffer(sample) else { return }
        let pts = CMSampleBufferGetPresentationTimeStamp(sample)
        if !started { writer.startSession(atSourceTime: pts); started = true }
        try? handler.perform([request], on: frame)
        var mask = last ?? CIImage(color: .black).cropped(to: CGRect(x: 0, y: 0, width: w, height: h))
        if let pb = request.results?.first?.pixelBuffer {
            let m = CIImage(cvPixelBuffer: pb)
            mask = m.transformed(by: CGAffineTransform(scaleX: CGFloat(w) / m.extent.width,
                                                       y: CGFloat(h) / m.extent.height))
            last = mask
        }
        while !input.isReadyForMoreMediaData { usleep(2000) }
        var out: CVPixelBuffer?
        CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &out)
        ctx.render(mask, to: out!)
        adaptor.append(out!, withPresentationTime: pts)
        n += 1
        if n % 150 == 0 { FileHandle.standardError.write("  matte \(n)/\(total)\n".data(using: .utf8)!) }
    }
}
if reader.status == .failed { fail("read failed: \(reader.error?.localizedDescription ?? "?")") }
input.markAsFinished()
let done = DispatchSemaphore(value: 0)
writer.finishWriting { done.signal() }
done.wait()
if writer.status != .completed { fail("write failed: \(writer.error?.localizedDescription ?? "?")") }
print("\(n) frames -> \(args[2])")
