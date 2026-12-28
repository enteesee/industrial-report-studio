import QtQuick

// Bộ icon hình học đơn sắc nét mảnh 1.5px trên lưới chuẩn 24px (SPEC 18 — không emoji, không màu mè)
Canvas {
    id: root
    property string name: "file"
    property color strokeColor: "#E6EDF3"
    property real lineWidth: 1.5

    width: 16
    height: 16
    antialiasing: true

    onNameChanged: requestPaint()
    onStrokeColorChanged: requestPaint()

    onPaint: {
        var ctx = getContext("2d")
        ctx.reset()
        ctx.strokeStyle = root.strokeColor
        ctx.fillStyle = root.strokeColor
        ctx.lineWidth = root.lineWidth * (24.0 / Math.max(12.0, Math.min(width, height)))
        ctx.lineCap = "round"
        ctx.lineJoin = "round"

        var s = Math.min(width, height) / 24.0
        ctx.scale(s, s)

        if (name === "edit") {
            ctx.beginPath()
            ctx.moveTo(4, 20); ctx.lineTo(8.5, 19); ctx.lineTo(19.5, 8); ctx.lineTo(16, 4.5); ctx.lineTo(5, 15.5); ctx.closePath()
            ctx.stroke()
            ctx.beginPath(); ctx.moveTo(13.5, 7); ctx.lineTo(17, 10.5); ctx.stroke()
        } else if (name === "chat") {
            ctx.beginPath()
            ctx.moveTo(4, 5); ctx.lineTo(20, 5); ctx.lineTo(20, 16); ctx.lineTo(9, 16); ctx.lineTo(5, 20); ctx.lineTo(5, 16); ctx.lineTo(4, 16); ctx.closePath()
            ctx.stroke()
            ctx.beginPath(); ctx.moveTo(8, 9.5); ctx.lineTo(16, 9.5); ctx.moveTo(8, 12.5); ctx.lineTo(13, 12.5); ctx.stroke()
        } else if (name === "globe") {
            ctx.beginPath(); ctx.arc(12, 12, 8.5, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(3.5, 12); ctx.lineTo(20.5, 12); ctx.moveTo(12, 3.5); ctx.lineTo(12, 20.5); ctx.stroke()
            ctx.beginPath(); ctx.ellipse(12, 12, 4.2, 8.5, 0, 0, Math.PI * 2); ctx.stroke()
        } else if (name === "slide") {
            ctx.strokeRect(3, 5, 18, 12)
            ctx.beginPath(); ctx.moveTo(12, 17); ctx.lineTo(12, 20.5); ctx.moveTo(8.5, 20.5); ctx.lineTo(15.5, 20.5); ctx.stroke()
        } else if (name === "chart") {
            ctx.beginPath()
            ctx.moveTo(4, 19); ctx.lineTo(20, 19)
            ctx.moveTo(7, 19); ctx.lineTo(7, 12)
            ctx.moveTo(12, 19); ctx.lineTo(12, 7)
            ctx.moveTo(17, 19); ctx.lineTo(17, 10)
            ctx.stroke()
        } else if (name === "image") {
            ctx.strokeRect(3.5, 4.5, 17, 15)
            ctx.beginPath(); ctx.arc(8.5, 9.5, 1.6, 0, Math.PI * 2); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(4.5, 17.5); ctx.lineTo(10, 13); ctx.lineTo(13.5, 16); ctx.lineTo(16.5, 12.5); ctx.lineTo(19.5, 17.5); ctx.stroke()
        } else if (name === "code") {
            ctx.beginPath()
            ctx.moveTo(8.5, 7); ctx.lineTo(3.5, 12); ctx.lineTo(8.5, 17)
            ctx.moveTo(15.5, 7); ctx.lineTo(20.5, 12); ctx.lineTo(15.5, 17)
            ctx.moveTo(13.5, 5.5); ctx.lineTo(10.5, 18.5)
            ctx.stroke()
        } else if (name === "play") {
            ctx.beginPath(); ctx.moveTo(7, 5); ctx.lineTo(19, 12); ctx.lineTo(7, 19); ctx.closePath(); ctx.fill()
        } else if (name === "stop") {
            ctx.fillRect(6, 6, 12, 12)
        } else if (name === "save") {
            ctx.strokeRect(4, 4, 16, 16)
            ctx.strokeRect(8, 4, 8, 5.5)
            ctx.strokeRect(7, 13, 10, 7)
        } else if (name === "folder") {
            ctx.beginPath()
            ctx.moveTo(3, 6.5); ctx.lineTo(9.5, 6.5); ctx.lineTo(11.5, 9); ctx.lineTo(21, 9); ctx.lineTo(21, 19); ctx.lineTo(3, 19); ctx.closePath()
            ctx.stroke()
        } else if (name === "file") {
            ctx.beginPath()
            ctx.moveTo(6, 3); ctx.lineTo(14.5, 3); ctx.lineTo(18.5, 7); ctx.lineTo(18.5, 21); ctx.lineTo(6, 21); ctx.closePath()
            ctx.stroke()
            ctx.beginPath(); ctx.moveTo(14.5, 3); ctx.lineTo(14.5, 7); ctx.lineTo(18.5, 7); ctx.stroke()
        } else if (name === "export") {
            ctx.beginPath()
            ctx.moveTo(12, 15.5); ctx.lineTo(12, 4)
            ctx.moveTo(7.5, 8.5); ctx.lineTo(12, 4); ctx.lineTo(16.5, 8.5)
            ctx.moveTo(4.5, 15.5); ctx.lineTo(4.5, 20); ctx.lineTo(19.5, 20); ctx.lineTo(19.5, 15.5)
            ctx.stroke()
        } else if (name === "undo") {
            ctx.beginPath()
            ctx.moveTo(8, 6); ctx.lineTo(4, 10); ctx.lineTo(8, 14)
            ctx.moveTo(4.5, 10); ctx.lineTo(15, 10)
            ctx.arc(15, 14, 4, -Math.PI / 2, Math.PI / 2, false)
            ctx.lineTo(10, 18)
            ctx.stroke()
        } else if (name === "redo") {
            ctx.beginPath()
            ctx.moveTo(16, 6); ctx.lineTo(20, 10); ctx.lineTo(16, 14)
            ctx.moveTo(19.5, 10); ctx.lineTo(9, 10)
            ctx.arc(9, 14, 4, -Math.PI / 2, Math.PI / 2, true)
            ctx.lineTo(14, 18)
            ctx.stroke()
        } else if (name === "sun") {
            ctx.beginPath(); ctx.arc(12, 12, 4.2, 0, Math.PI * 2); ctx.stroke()
            var rays = [[12,3,12,5.2],[12,18.8,12,21],[3,12,5.2,12],[18.8,12,21,12],[5.6,5.6,7.2,7.2],[16.8,16.8,18.4,18.4],[18.4,5.6,16.8,7.2],[7.2,16.8,5.6,18.4]]
            for (var i = 0; i < rays.length; i++) {
                ctx.beginPath(); ctx.moveTo(rays[i][0], rays[i][1]); ctx.lineTo(rays[i][2], rays[i][3]); ctx.stroke()
            }
        } else if (name === "moon") {
            ctx.beginPath()
            ctx.arc(12.5, 12, 7.2, 0.35 * Math.PI, 1.65 * Math.PI, false)
            ctx.arc(16, 10.2, 5.4, 1.45 * Math.PI, 0.55 * Math.PI, true)
            ctx.closePath(); ctx.stroke()
        } else if (name === "plus") {
            ctx.beginPath(); ctx.moveTo(12, 5); ctx.lineTo(12, 19); ctx.moveTo(5, 12); ctx.lineTo(19, 12); ctx.stroke()
        } else if (name === "trash") {
            ctx.beginPath(); ctx.moveTo(5, 7); ctx.lineTo(19, 7); ctx.moveTo(9, 4); ctx.lineTo(15, 4); ctx.stroke()
            ctx.strokeRect(6.5, 7, 11, 13)
        } else if (name === "layers" || name === "skills") {
            ctx.strokeRect(4, 4.5, 16, 4.5)
            ctx.strokeRect(4, 11, 16, 3.8)
            ctx.strokeRect(4, 16.5, 16, 3.2)
        } else if (name === "sliders" || name === "settings") {
            ctx.beginPath(); ctx.moveTo(4, 7); ctx.lineTo(20, 7); ctx.moveTo(4, 12); ctx.lineTo(20, 12); ctx.moveTo(4, 17); ctx.lineTo(20, 17); ctx.stroke()
            ctx.fillRect(8, 5, 3, 4); ctx.fillRect(14, 10, 3, 4); ctx.fillRect(9.5, 15, 3, 4)
        } else if (name === "history") {
            ctx.beginPath(); ctx.arc(12, 12, 7.8, 0, Math.PI * 2); ctx.moveTo(12, 7.5); ctx.lineTo(12, 12.2); ctx.lineTo(15.5, 14.2); ctx.stroke()
        } else if (name === "panel") {
            ctx.strokeRect(3.5, 4.5, 17, 15)
            ctx.beginPath(); ctx.moveTo(14.5, 4.5); ctx.lineTo(14.5, 19.5); ctx.stroke()
        } else if (name === "lock") {
            ctx.strokeRect(5.5, 11, 13, 9)
            ctx.beginPath(); ctx.arc(12, 11, 3.8, Math.PI, 0, false); ctx.stroke()
        } else if (name === "check") {
            ctx.beginPath(); ctx.moveTo(5, 12.5); ctx.lineTo(10, 17.5); ctx.lineTo(19, 7); ctx.stroke()
        } else if (name === "x") {
            ctx.beginPath(); ctx.moveTo(6, 6); ctx.lineTo(18, 18); ctx.moveTo(18, 6); ctx.lineTo(6, 18); ctx.stroke()
        }
    }
}
