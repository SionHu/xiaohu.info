import Vision
import Foundation
for path in CommandLine.arguments.dropFirst() {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = false
    do {
        try VNImageRequestHandler(url:URL(fileURLWithPath:path)).perform([request])
        print((request.results ?? []).compactMap{$0.topCandidates(1).first?.string}.joined(separator:" "))
    } catch { print("") }
}
