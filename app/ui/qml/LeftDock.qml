import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Cột trái gọn thoáng theo Demo v2: 4 Chế độ ngang hàng + Nguồn tham chiếu (icon đơn sắc nét mảnh, ít chữ)
Rectangle {
    id: dock
    objectName: "leftDock"
    color: studio.palette.surface

    // Giữ thuộc tính activeTab tương thích kiểm thử cũ (0=Mặc định gọn v2, 3=Mở nhanh Theme/Settings)
    property int activeTab: 0
    signal requestAddFiles()
    signal requestLoadPptx()
    signal requestExportCsv()
    signal requestOpenSettings(int sectionIndex)

    onActiveTabChanged: {
        if (activeTab === 3) {
            // Chuyển mượt sang hiển thị nhanh bộ chọn theme ngay trong cột trái khi cần
        }
    }

    function iconForSource(item) {
        var k = String(item.kind || "").toLowerCase()
        var r = String(item.role || "").toLowerCase()
        var n = String(item.name || "").toLowerCase()
        if (k === "pptx" || n.endsWith(".pptx")) return "slide"
        if (r === "data" || n.endsWith(".xlsx") || n.endsWith(".csv")) return "chart"
        if (k === "image" || r === "style_reference") return "image"
        if (k === "code" || r === "code") return "code"
        return "file"
    }

    function badgeForSource(item) {
        var r = String(item.role || "").toLowerCase()
        var n = String(item.name || "").toLowerCase()
        if (n.endsWith(".pptx")) return "slide"
        if (r === "data" || n.endsWith(".xlsx") || n.endsWith(".csv")) return "KPI"
        if (r === "style_reference" || String(item.kind || "") === "image") return "theme"
        if (r === "code" || String(item.kind || "") === "code") return "code"
        return ""
    }

    Rectangle {
        anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right
        width: 1; color: studio.palette.border
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 14

        // ==================== CHẾ ĐỘ (4 CHẾ ĐỘ NGANG HÀNG) ====================
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4

            Text {
                text: "CHẾ ĐỘ"
                color: studio.palette.textMuted
                font.family: studio.sansFont
                font.pixelSize: 10
                font.weight: Font.Bold
                font.letterSpacing: 1.0
                Layout.bottomMargin: 4
            }

            Repeater {
                model: [
                    { id: "edit_pptx", label: "Sửa slide", icon: "edit" },
                    { id: "create_from_files", label: "Tạo từ file", icon: "file" },
                    { id: "create_from_text", label: "Tạo từ mô tả", icon: "chat" },
                    { id: "translate_pptx", label: "Dịch tài liệu", icon: "globe" }
                ]
                Rectangle {
                    Layout.fillWidth: true
                    height: 36
                    radius: 6
                    property bool active: studio.reportMode === modelData.id
                    color: active ? studio.palette.surfaceAlt : (modeMa.containsMouse ? studio.palette.surfaceHover : "transparent")
                    border.width: active ? 1 : 0
                    border.color: studio.palette.border
                    Behavior on color { ColorAnimation { duration: 120 } }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10; anchors.rightMargin: 10
                        spacing: 10
                        IconGlyph {
                            name: modelData.icon
                            width: 15; height: 15
                            strokeColor: parent.parent.active ? studio.palette.accent : studio.palette.textMuted
                        }
                        Text {
                            Layout.fillWidth: true
                            text: modelData.label
                            color: parent.parent.active ? studio.palette.text : studio.palette.textMuted
                            font.family: studio.sansFont
                            font.pixelSize: 12
                            font.weight: parent.parent.active ? Font.DemiBold : Font.Normal
                            elide: Text.ElideRight
                        }
                    }

                    MouseArea {
                        id: modeMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: studio.setReportMode(modelData.id)
                    }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }

        // ==================== NGUỒN THAM CHIẾU ====================
        ColumnLayout {
            visible: dock.activeTab !== 3
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "NGUỒN THAM CHIẾU"
                    color: studio.palette.textMuted
                    font.family: studio.sansFont
                    font.pixelSize: 10
                    font.weight: Font.Bold
                    font.letterSpacing: 1.0
                    Layout.fillWidth: true
                }
                Button {
                    implicitWidth: 24; implicitHeight: 24
                    ToolTip.visible: hovered; ToolTip.text: "Thêm file nguồn (tài liệu, Excel, code, ảnh mẫu)"
                    background: Rectangle { radius: 4; color: parent.hovered ? studio.palette.surfaceHover : "transparent" }
                    contentItem: IconGlyph { anchors.centerIn: parent; name: "plus"; width: 14; height: 14; strokeColor: studio.palette.textMuted }
                    onClicked: dock.requestAddFiles()
                }
            }

            // Nút mở PPTX gốc khi ở chế độ Sửa slide / Dịch
            Rectangle {
                visible: studio.reportMode === "edit_pptx" || studio.reportMode === "translate_pptx"
                Layout.fillWidth: true; height: 32; radius: 5
                color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 9; anchors.rightMargin: 9; spacing: 8
                    IconGlyph { name: "slide"; width: 14; height: 14; strokeColor: studio.palette.accent }
                    Text {
                        Layout.fillWidth: true
                        text: (studio.currentProject.source_pptx && studio.currentProject.source_pptx.filename) || "Mở file .pptx gốc..."
                        color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 11; elide: Text.ElideRight
                    }
                    Text {
                        visible: studio.slidesList.length > 0
                        text: studio.slidesList.length + " slide"
                        color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 10
                    }
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: dock.requestLoadPptx() }
            }

            // Danh sách nguồn tham chiếu gọn gàng (như Demo v2)
            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 4
                model: studio.referencesList
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                delegate: Rectangle {
                    width: ListView.view.width
                    height: 34
                    radius: 5
                    color: srcMa.containsMouse ? studio.palette.surfaceAlt : "transparent"
                    opacity: modelData.enabled !== false ? 1.0 : 0.45

                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 6; anchors.rightMargin: 6; spacing: 8
                        IconGlyph {
                            name: dock.iconForSource(modelData)
                            width: 14; height: 14
                            strokeColor: studio.palette.textMuted
                        }
                        Text {
                            Layout.fillWidth: true
                            text: modelData.name || "Nguồn"
                            color: studio.palette.text
                            font.family: studio.sansFont
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }
                        Text {
                            property string tag: dock.badgeForSource(modelData)
                            visible: tag.length > 0
                            text: tag
                            color: studio.palette.textMuted
                            font.family: studio.monoFont
                            font.pixelSize: 10
                        }
                    }

                    MouseArea {
                        id: srcMa
                        anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: studio.toggleReference(index)
                    }
                }
            }

            // Trạng thái trống tinh gọn khi chưa thêm nguồn
            Rectangle {
                visible: studio.referencesList.length === 0
                Layout.fillWidth: true; height: 48; radius: 6
                color: "transparent"; border.width: 1; border.color: studio.palette.border
                RowLayout {
                    anchors.centerIn: parent; spacing: 6
                    IconGlyph { name: "plus"; width: 13; height: 13; strokeColor: studio.palette.textMuted }
                    Text { text: "Thêm nguồn / code / ảnh"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11 }
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: dock.requestAddFiles() }
            }
        }

        // Chế độ xem nhanh Theme khi activeTab === 3 (tương thích test & chuyển nhanh)
        ScrollView {
            visible: dock.activeTab === 3
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true
            ColumnLayout {
                width: dock.width - 30; spacing: 6
                Text { text: "THEME NHANH"; color: studio.palette.textMuted; font.pixelSize: 10; font.weight: Font.Bold }
                Repeater {
                    model: studio.themesList
                    ThemePreviewCard {
                        Layout.fillWidth: true
                        themeData: modelData
                        selected: studio.activeSlideTheme.id === modelData.id
                        onClicked: studio.selectTheme(modelData.id)
                    }
                }
            }
        }

        // Nút mở nhanh Kỹ năng .md & Style Reference ở chân cột trái
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            Button {
                Layout.fillWidth: true; implicitHeight: 28
                background: Rectangle { radius: 5; color: parent.hovered ? studio.palette.surfaceHover : studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                contentItem: RowLayout {
                    spacing: 5
                    Item { Layout.fillWidth: true }
                    IconGlyph { name: "skills"; width: 13; height: 13; strokeColor: studio.palette.textMuted }
                    Text { text: "Kỹ năng (" + studio.skillsList.length + ")"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10 }
                    Item { Layout.fillWidth: true }
                }
                onClicked: dock.requestOpenSettings(0)
            }
            Button {
                implicitWidth: 30; implicitHeight: 28
                ToolTip.visible: hovered; ToolTip.text: "Style Reference & Theme"
                background: Rectangle { radius: 5; color: parent.hovered ? studio.palette.surfaceHover : studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                contentItem: IconGlyph { anchors.centerIn: parent; name: "image"; width: 13; height: 13; strokeColor: studio.palette.textMuted }
                onClicked: dock.requestOpenSettings(1)
            }
        }
    }
}
