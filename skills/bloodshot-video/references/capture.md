# Capture real screens safely

The film must show the product as it is, without showing anyone's data.

## Before you start

1. Create a scratch folder outside the repository. Put the throwaway data, scripts and raw captures there.
2. Point the product at throwaway data: its own env var or flag for the data folder, a scratch `HOME`, or a demo account. Check: list the data before adding any; it must be empty.
3. Seed believable fake content. Mark secrets as fake inside the value (`sk-…FAKE`).

Never capture the user's real vault, inbox, projects or tokens, even briefly.

## Commands

1. Run each command that will appear, exactly as it will appear, in the shell the viewer would use. Include line breaks and quoting. A command that works only with extra text you left out must not be shown.
2. Copy the real output. Shorten by leaving out whole lines, never by editing one.
3. Redraw it in the film with `terminal`, `mono` and `type_line`; redrawn text stays sharp.

## Mac windows

1. Build a debug copy with another bundle identifier in the scratch folder, so the user's installed app and settings stay untouched.
2. List the app's windows with the script below (id, width, height), then capture one with `screencapture -x -o -l<id> out.png`. Some apps own hidden helper windows: capture each id and keep the picture that shows the real window.
3. Window size remembered from earlier? Delete the saved state of the debug copy's bundle identifier only.

```swift
// swift windows.swift "App Name"
import CoreGraphics
import Foundation
let name = CommandLine.arguments[1]
let all = CGWindowListCopyWindowInfo([.optionAll, .excludeDesktopElements], kCGNullWindowID) as! [[String: Any]]
for w in all where (w[kCGWindowOwnerName as String] as? String) == name {
    let b = w[kCGWindowBounds as String] as! [String: Any]
    print(w[kCGWindowNumber as String]!, b["Width"]!, b["Height"]!)
}
```

If macOS asks for screen-recording permission, stop and ask the user to grant it.

## iPhone and iPad

1. Create and start a new simulator for the film: `id=$(xcrun simctl create bsv-film "<device type>")`, then `xcrun simctl bootstatus "$id" -b`. `xcrun simctl list devicetypes` lists the types. Install the simulator build with `xcrun simctl install "$id" <path to .app>` and start it with `xcrun simctl launch "$id" <bundle id>`. Never install into, reset or change a simulator the user already has: installing over an app replaces it, and uninstalling deletes its data.
2. Set a clean status bar with `xcrun simctl status_bar <id> override --time 9:41 --batteryState charged --batteryLevel 100`.
3. Capture with `xcrun simctl io <id> screenshot out.png`.
4. When done, run `xcrun simctl shutdown <id>`, then `xcrun simctl delete <id>`, for the simulator you created, and no other.

## Web pages

Capture at 2× device scale in a clean browser profile, at the width the film will show. Hide nothing that changes the meaning, such as a "beta" badge.

## When there is nothing to capture

Draw a plain picture and call it an illustration in the report. Use generic labels (file types, grey bars), never invented product screens, names or numbers. Make it 2 px per point of the card or more: 1600 × 900 px for an 800 × 450 point card. Labels need at least 12 points as shown on screen. Any tool will do: HTML in a headless browser, SVG, or `magick`.

## Prepare the pictures

- Convert to 8-bit sRGB PNG: `magick in.png -strip -colorspace sRGB -depth 8 PNG32:out.png`. Mac captures are often Display P3; use `sips --matchTo '/System/Library/ColorSync/Profiles/sRGB Profile.icc' in.png --out out.png` first, or colours shift.
- Aim for at least 2 px per point at the largest size it is shown; more for a push-in.
- Crop to the card's shape. Leave the corners square: the kit rounds them.
- Look at every picture for real names, emails, paths and tokens before it goes in `assets/`.
