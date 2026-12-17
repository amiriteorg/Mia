// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "MiaOrb",
    platforms: [.macOS(.v14), .iOS(.v17), .watchOS(.v10)],
    products: [.library(name: "Presence", targets: ["Presence"])],
    targets: [
        .executableTarget(name: "MiaOrb", dependencies: ["Presence"]),
        .target(name: "Presence"),
        .testTarget(name: "PresenceTests", dependencies: ["Presence"])
    ]
)
