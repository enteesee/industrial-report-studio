import QtQuick

// Icon SVG Lucide đơn sắc nét mảnh nhất quán (nạp qua LucideIconProvider `image://lucide/...`, nét 1.65px HiDPI)
Item {
    id: root
    property string name: "file"
    property color strokeColor: "#CBD5E1"
    property real strokeWidth: 1.75
    property real lineWidth: strokeWidth // tương thích ngược

    implicitWidth: 16
    implicitHeight: 16
    width: implicitWidth
    height: implicitHeight

    function _hex(c) {
        var col = Qt.color(c)
        function part(v) {
            var s = Math.round(Math.max(0, Math.min(255, v * 255))).toString(16)
            return s.length < 2 ? "0" + s : s
        }
        return part(col.r) + part(col.g) + part(col.b)
    }

    Image {
        anchors.fill: parent
        smooth: true
        mipmap: false
        asynchronous: false
        cache: true
        fillMode: Image.PreserveAspectFit
        sourceSize.width: Math.max(24, Math.round(root.width * 2))
        sourceSize.height: Math.max(24, Math.round(root.height * 2))
        source: "image://lucide/" + encodeURIComponent(root.name || "file")
                + "?color=" + root._hex(root.strokeColor)
                + "&sw=" + Number(root.lineWidth || 1.75).toFixed(2)
    }
}
