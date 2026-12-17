import Foundation
import ImageIO

// ImageIO exposes HEIC EXIF and Apple's Live Photo asset identifier without decoding pixels.
for path in CommandLine.arguments.dropFirst() {
    let url = URL(fileURLWithPath: path) as CFURL
    var row: [String: Any] = [:]
    if let src = CGImageSourceCreateWithURL(url, nil),
       let props = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [String: Any] {
        let exif = props["{Exif}"] as? [String: Any]
        let apple = props["{MakerApple}"] as? [String: Any]
        row["date"] = exif?["DateTimeOriginal"]
        row["offset"] = exif?["OffsetTimeOriginal"]
        row["identifier"] = apple?["17"] as? String
        let orientation = props["Orientation"] as? Int ?? 1
        let rotated = orientation >= 5
        row["orientation"] = orientation
        row["encoded_width"] = props["PixelWidth"]
        row["encoded_height"] = props["PixelHeight"]
        row["rotation"] = [3: 180, 6: -90, 8: 90][orientation] ?? 0
        row["width"] = props[rotated ? "PixelHeight" : "PixelWidth"]
        row["height"] = props[rotated ? "PixelWidth" : "PixelHeight"]
    }
    print(String(decoding: try JSONSerialization.data(withJSONObject: row), as: UTF8.self))
}
