// HDR (HLG / PQ) -> SDR Rec.709 with Apple's own tone mapping (the same conversion Photos
// uses when it exports HDR as SDR). Output is ProRes 422 + LPCM, so nothing is lost before
// the cut. Compiled by setup.sh into ~/.talking-head-edit/bin/to_sdr; called by to_sdr.py.
//
//   to_sdr <in.mov> <out.mov>
import AVFoundation

let args = CommandLine.arguments
guard args.count == 3 else {
  FileHandle.standardError.write("usage: to_sdr <in> <out.mov>\n".data(using: .utf8)!)
  exit(2)
}
let asset = AVURLAsset(url: URL(fileURLWithPath: args[1]))
let out = URL(fileURLWithPath: args[2])
try? FileManager.default.removeItem(at: out)

var code: Int32 = 1
let done = DispatchSemaphore(value: 0)
Task {
  defer { done.signal() }
  do {
    let comp = try await AVMutableVideoComposition.videoComposition(withPropertiesOf: asset)
    comp.colorPrimaries = AVVideoColorPrimaries_ITU_R_709_2
    comp.colorTransferFunction = AVVideoTransferFunction_ITU_R_709_2
    comp.colorYCbCrMatrix = AVVideoYCbCrMatrix_ITU_R_709_2
    guard let ex = AVAssetExportSession(asset: asset, presetName: AVAssetExportPresetAppleProRes422LPCM) else {
      print("to_sdr: could not create an export session"); return
    }
    ex.videoComposition = comp
    ex.outputURL = out
    ex.outputFileType = .mov
    await ex.export()
    if ex.status == .completed { code = 0 } else { print("to_sdr: export failed: \(String(describing: ex.error))") }
  } catch {
    print("to_sdr: \(error)")
  }
}
done.wait()
exit(code)
