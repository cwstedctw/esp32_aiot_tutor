pragma Singleton
import QtQuick

QtObject {
    // Kid-friendly bright palette — soft cream + candy accents
    readonly property color bg:        "#FFF8E7"   // warm cream
    readonly property color surface:   "#FFFFFF"   // white card
    readonly property color surface2:  "#FFEFD5"   // peach
    readonly property color border:    "#FCD5A8"   // soft amber

    readonly property color text:      "#3F3D56"   // soft indigo
    readonly property color textDim:   "#7A7895"

    readonly property color accent:    "#FF8FAB"   // pink
    readonly property color accent2:   "#FFD166"   // sunshine
    readonly property color success:   "#06D6A0"   // mint
    readonly property color danger:    "#EF476F"   // watermelon
    readonly property color warning:   "#F4A261"   // orange
    readonly property color info:      "#118AB2"   // sky

    // Bubble palette
    readonly property color bubbleAi:   "#E8F4FD"   // sky blue tint
    readonly property color bubbleAiBorder: "#118AB2"
    readonly property color bubbleKid:  "#FFE5EC"   // pink tint
    readonly property color bubbleKidBorder: "#FF8FAB"
    readonly property color bubbleSystem: "#FFEFD5" // peach
    readonly property color bubbleSystemBorder: "#F4A261"

    // Code panel
    readonly property color codeBg:    "#FAFAFA"
    readonly property color codeText:  "#3F3D56"
    readonly property color codeBorder: "#E5DBC9"

    // Fonts — bigger for kids
    readonly property string fontFamily: "Microsoft JhengHei UI, Segoe UI, Noto Sans TC, sans-serif"
    readonly property string fontMono:   "Consolas, Cascadia Code, monospace"
    readonly property int fontXl: 22
    readonly property int fontLg: 18
    readonly property int fontMd: 16
    readonly property int fontSm: 14

    // Sizing — rounder, more padding
    readonly property int radius: 22
    readonly property int radiusSm: 12
    readonly property int spacing: 14
    readonly property int spacingLg: 20

    // Virtual board (yellow PCB) palette
    readonly property color boardBg:     "#FCD34D"
    readonly property color boardBorder: "#92400E"
    readonly property color boardLabel:  "#92400E"
    readonly property color titleBar:    "#92400E"
    readonly property color titleText:   "#FFFBEB"
    readonly property color ledOff:      "#1F2937"
    readonly property color ledRed:      "#EF4444"
    readonly property color ledYellow:   "#FBBF24"
    readonly property color ledGreen:    "#22C55E"
}
