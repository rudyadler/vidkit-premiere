// macsense: Apple on-device analysis for the library index. Compiled on first use by vidkit.library.
//   macsense sound <audiofile> [windowSec]   -> JSON lines {t, top:[[label,conf]...]}
//   macsense frames [--subjects] <img...>    -> JSON lines per image {path, faces:[{box,q}], humans, aes, utility};
//                                               --subjects adds people:[{box,conf}], salient:[{box,conf}] (the objects that stand out)
//                                               and figures: how sure scene classification is that people are in it (0-1),
//                                               which finds the small and turned-away people the detectors miss,
//                                               and sky: how sure it is that sky, a sunset or sunrise sky, and a night
//                                               sky are in view (0-1 each), the light a viewer sees
//   macsense prints <img...>                 -> {paths, distances}: Vision feature-print distance between every pair
//                                               (0 the same picture; under ~0.5 the same view, over ~0.8 unrelated)
import Foundation
import Vision
import SoundAnalysis
import AVFoundation

func emit(_ o: Any) {
    let d = try! JSONSerialization.data(withJSONObject: o, options: [.sortedKeys])
    FileHandle.standardOutput.write(d); FileHandle.standardOutput.write("\n".data(using: .utf8)!)
}
func r3(_ x: Double) -> Double { (x * 1000).rounded() / 1000 }
/// A Vision box (normalised, origin bottom left) with its confidence.
func boxed(_ o: VNDetectedObjectObservation) -> [String: Any] {
    let b = o.boundingBox
    return ["box": [b.minX, b.minY, b.width, b.height].map { r3(Double($0)) }, "conf": r3(Double(o.confidence))]
}

final class SoundObs: NSObject, SNResultsObserving {
    func request(_ request: SNRequest, didProduce result: SNResult) {
        guard let r = result as? SNClassificationResult else { return }
        let top = r.classifications.prefix(5).filter { $0.confidence > 0.05 }.map { [$0.identifier, r3(Double($0.confidence))] as [Any] }
        emit(["t": (r.timeRange.start.seconds * 100).rounded() / 100, "top": top])
    }
    func request(_ request: SNRequest, didFailWithError error: Error) { FileHandle.standardError.write("fail \(error)\n".data(using: .utf8)!) }
}

let args = CommandLine.arguments
switch args.count > 1 ? args[1] : "" {
case "sound":
    let req = try SNClassifySoundRequest(classifierIdentifier: .version1)
    req.windowDuration = CMTime(seconds: args.count > 3 ? Double(args[3])! : 1.5, preferredTimescale: 48000)
    req.overlapFactor = 0.5
    let an = try SNAudioFileAnalyzer(url: URL(fileURLWithPath: args[2]))
    let obs = SoundObs()
    try an.add(req, withObserver: obs)
    an.analyze()
case "frames":
    let subjects = args.dropFirst(2).first == "--subjects"
    for p in args.dropFirst(subjects ? 3 : 2) {
        let h = VNImageRequestHandler(url: URL(fileURLWithPath: p))
        let rect = VNDetectFaceRectanglesRequest()
        let aes = VNCalculateImageAestheticsScoresRequest()
        let humans = VNDetectHumanRectanglesRequest()
        humans.upperBodyOnly = !subjects  // a crop placed on people needs their whole bodies
        let salient = VNGenerateObjectnessBasedSaliencyImageRequest()
        let scene = VNClassifyImageRequest()
        do { try h.perform([rect, aes, humans] + (subjects ? [salient, scene] : [])) } catch { emit(["path": p, "error": "\(error)"]); continue }
        var out: [String: Any] = ["path": p, "humans": (humans.results ?? []).count]
        if subjects {
            out["people"] = (humans.results ?? []).map(boxed)
            out["salient"] = (salient.results?.first?.salientObjects ?? []).map(boxed)
            let label = { (id: String) in r3(Double(scene.results?.first { $0.identifier == id }?.confidence ?? 0)) }
            out["figures"] = label("people")
            out["sky"] = ["sky": label("sky"), "sunset": label("sunset_sunrise"), "night": label("night_sky")]
        }
        var fobs: [VNFaceObservation] = rect.results ?? []
        if !fobs.isEmpty {
            let q = VNDetectFaceCaptureQualityRequest()
            q.inputFaceObservations = fobs
            if (try? h.perform([q])) != nil, let r = q.results { fobs = r }
        }
        out["faces"] = fobs.map { f -> [String: Any] in
            let b = f.boundingBox
            var d: [String: Any] = ["box": [b.minX, b.minY, b.width, b.height].map { r3(Double($0)) }]
            if let q = f.faceCaptureQuality { d["q"] = r3(Double(q)) }
            return d
        }
        if let a = aes.results?.first { out["aes"] = r3(Double(a.overallScore)); out["utility"] = a.isUtility }
        emit(out)
    }
case "prints":
    let paths = Array(args.dropFirst(2))
    let prints = paths.map { p -> VNFeaturePrintObservation? in
        let r = VNGenerateImageFeaturePrintRequest()
        try? VNImageRequestHandler(url: URL(fileURLWithPath: p)).perform([r])
        return r.results?.first
    }
    let distances = prints.map { a in prints.map { b -> Any in
        var d: Float = 0
        guard let a, let b, (try? a.computeDistance(&d, to: b)) != nil else { return NSNull() }
        return r3(Double(d))
    } }
    emit(["paths": paths, "distances": distances])
default:
    print("usage: macsense sound <file> [windowSec] | frames [--subjects] <img...> | prints <img...>")
}
