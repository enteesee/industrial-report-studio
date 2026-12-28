pragma Singleton
import QtQuick

// Tập trung toàn bộ Design Token 2026 (Linear / Raycast × ISA-101): spacing bội 4/8, radius 8/10/12/14/16, type scale, motion 140ms
QtObject {
    // Spacing scale (4px base grid)
    readonly property int sp1: 4
    readonly property int sp2: 8
    readonly property int sp3: 12
    readonly property int sp4: 16
    readonly property int sp5: 20
    readonly property int sp6: 24

    // Border radius scale
    readonly property int rXs: 5
    readonly property int rSm: 6
    readonly property int rMd: 8
    readonly property int rLg: 10
    readonly property int rXl: 12
    readonly property int r2xl: 14
    readonly property int r3xl: 16
    readonly property int rPill: 999

    // Typography scale (Desktop 2026: body 13-14, label 11-12, title 18-22)
    readonly property int fsMicro: 10
    readonly property int fsLabel: 11
    readonly property int fsSm: 12
    readonly property int fsBody: 13
    readonly property int fsMd: 14
    readonly property int fsTitle: 18
    readonly property int fsHero: 22

    // Motion durations (ms) — guide GPT/Fluent 2: hover 100-140, press 80-120, dropdown 150-190, dialog 180-220
    property bool reduceMotion: false
    readonly property int animPress: reduceMotion ? 0 : 100
    readonly property int animHover: reduceMotion ? 0 : 120
    readonly property int animDropdown: reduceMotion ? 0 : 170
    readonly property int animDialog: reduceMotion ? 0 : 200
    readonly property int animInstant: animPress
    readonly property int animFast: animHover
    readonly property int animNormal: animDropdown

    // Control heights
    readonly property int hSm: 28
    readonly property int hMd: 34
    readonly property int hLg: 40

    function withAlpha(hexColor, alpha) {
        var c = Qt.color(hexColor)
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    function colorHex(c) {
        var col = Qt.color(c)
        function ch(v) {
            var s = Math.round(Math.max(0, Math.min(255, v * 255))).toString(16)
            return s.length < 2 ? "0" + s : s
        }
        return "#" + ch(col.r) + ch(col.g) + ch(col.b)
    }
}
