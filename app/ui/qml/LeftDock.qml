import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Cột trái 2026: 4 Chế độ với vạch nhấn tinh tế + Nguồn tham chiếu giàu ngữ cảnh + thanh tiện ích đáy
Rectangle {
    id: dock
    objectName: "leftDock"
    color: studio.palette.surface

    // Giữ thuộc tính activeTab tương thích kiểm thử cũ (0=Mặc định, 3=Xem nhanh Theme)
    property int activeTab: 0
    signal requestAddFiles()
    signal requestLoadPptx()
    signal requestExportCsv()
    signal requestOpenSettings(int sectionIndex)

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
        if (n.endsWith(".pptx")) return "PPTX"
        if (r === "data" || n.endsWith(".xlsx") || n.endsWith(".csv")) return "KPI"
        if (r === "style_reference" || String(item.kind || "") === "image") return "STYLE"
        if (r === "code" || String(item.kind || "") === "code") return "CODE"
        return "DOC"
    }

    Rectangle {
        anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right
        width: 1; color: studio.palette.border
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 12; anchors.rightMargin: 12
        anchors.topMargin: 14; anchors.bottomMargin: 12
        spacing: 12

        // ==================== CHẾ ĐỘ (4 CHẾ ĐỘ NGANG HÀNG) ====================
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 3

            Text {
                text: "CHẾ ĐỘ LÀM VIỆC"
                color: studio.palette.textMuted
                font.family: studio.sansFont
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 0.9
                Layout.leftMargin: 6
                Layout.bottomMargin: 4
            }

            Repeater {
                model: [
                    { id: "edit_pptx", label: "Sửa slide", icon: "edit" },
                    { id: "create_from_files", label: "Tạo từ file", icon: "file" },
                    { id: "create_from_text", label: "Tạo từ mô tả", icon: "chat" },
                    { id: "translate_pptx", label: "Dịch tài liệu", icon: "translate" }
                ]
                Rectangle {
                    Layout.fillWidth: true
                    height: 36
                    radius: DesignTokens.rMd
                    property bool active: studio.reportMode === modelData.id
                    color: active
                           ? (modeMa.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
                           : (modeMa.pressed ? studio.palette.surfaceActive : (modeMa.containsMouse ? studio.palette.surfaceHover : "transparent"))
                    border.width: active ? 1 : 0
                    border.color: studio.palette.selectedBorder

                    Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                    // Vạch nhấn dọc mảnh bên trái (Linear-style active nav indicator)
                    Rectangle {
                        visible: parent.active
                        width: 3
                        height: 16
                        radius: 1.5
                        anchors.left: parent.left
                        anchors.leftMargin: 3
                        anchors.verticalCenter: parent.verticalCenter
                        color: studio.palette.accent
                    }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12; anchors.rightMargin: 10
                        spacing: 10
                        IconGlyph {
                            name: modelData.icon
                            width: 15; height: 15
                            strokeColor: parent.parent.active ? studio.palette.selectedAccent : studio.palette.textMuted
                            strokeWidth: parent.parent.active ? 1.9 : 1.65
                        }
                        Text {
                            Layout.fillWidth: true
                            text: modelData.label
                            color: parent.parent.active ? studio.palette.selectedText : studio.palette.textSecondary
                            font.family: studio.sansFont
                            font.pixelSize: 13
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

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

        // ==================== NGUỒN THAM CHIẾU ====================
        ColumnLayout {
            visible: dock.activeTab !== 3
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 4
                spacing: 6

                Text {
                    text: "NGUỒN THAM CHIẾU"
                    color: studio.palette.textMuted
                    font.family: studio.sansFont
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    font.letterSpacing: 0.9
                }

                Rectangle {
                    visible: studio.referencesList.length > 0
                    height: 17
                    radius: 4
                    implicitWidth: cntTxt.implicitWidth + 10
                    color: studio.palette.badgeBg
                    Text {
                        id: cntTxt
                        anchors.centerIn: parent
                        text: String(studio.referencesList.length)
                        color: studio.palette.textSecondary
                        font.family: studio.monoFont
                        font.pixelSize: 9
                        font.weight: Font.Bold
                    }
                }

                Item { Layout.fillWidth: true }

                StudioButton {
                    iconName: "plus"
                    variant: "ghost"
                    implicitWidth: 24; implicitHeight: 24; iconSize: 14
                    tooltipText: "Thêm file nguồn (tài liệu, Excel, code, ảnh mẫu)"
                    onClicked: dock.requestAddFiles()
                }
            }

            // Thẻ mở PPTX gốc khi ở chế độ Sửa slide / Dịch
            Rectangle {
                visible: studio.reportMode === "edit_pptx" || studio.reportMode === "translate_pptx"
                Layout.fillWidth: true
                height: 38
                radius: DesignTokens.rMd
                color: pptxMa.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceRaised
                border.width: 1
                border.color: (studio.currentProject.source_pptx && studio.currentProject.source_pptx.filename)
                              ? studio.palette.accentBorder : studio.palette.border

                Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 9; anchors.rightMargin: 8
                    spacing: 7
                    IconGlyph {
                        Layout.fillWidth: false
                        name: "slide"; width: 15; height: 15
                        strokeColor: studio.palette.accentFg
                    }
                    Text {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 36
                        text: (studio.currentProject.source_pptx && studio.currentProject.source_pptx.filename) || "Mở file .pptx gốc..."
                        color: studio.palette.text
                        font.family: studio.sansFont
                        font.pixelSize: 12
                        font.weight: Font.Medium
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        visible: studio.slidesList.length > 0
                        Layout.fillWidth: false
                        Layout.minimumWidth: slCountTxt.implicitWidth + 12
                        Layout.preferredWidth: slCountTxt.implicitWidth + 12
                        height: 19; radius: 4
                        color: studio.palette.accentSoft
                        border.width: 1
                        border.color: studio.palette.accentBorder
                        Text {
                            id: slCountTxt
                            anchors.centerIn: parent
                            text: studio.slidesList.length + " slide"
                            color: studio.palette.accentFg
                            font.family: studio.monoFont
                            font.pixelSize: 10
                            font.weight: Font.Bold
                        }
                    }
                }
                MouseArea {
                    id: pptxMa
                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: dock.requestLoadPptx()
                }
            }

            // Danh sách nguồn tham chiếu gọn gàng, dễ quét
            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 3
                model: studio.referencesList
                ScrollBar.vertical: StudioScrollBar {}

                delegate: Rectangle {
                    width: ListView.view.width
                    height: 34
                    radius: DesignTokens.rSm
                    color: srcMa.containsMouse ? studio.palette.surfaceHover : "transparent"
                    opacity: modelData.enabled !== false ? 1.0 : 0.42

                    Behavior on color { ColorAnimation { duration: DesignTokens.animInstant } }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 7; anchors.rightMargin: 6
                        spacing: 7
                        IconGlyph {
                            name: dock.iconForSource(modelData)
                            width: 14; height: 14
                            strokeColor: modelData.enabled !== false ? studio.palette.textSecondary : studio.palette.textMuted
                        }
                        Text {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 40
                            text: modelData.name || "Nguồn"
                            color: modelData.enabled !== false ? studio.palette.text : studio.palette.disabledText
                            font.family: studio.sansFont
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                        Rectangle {
                            property string tag: dock.badgeForSource(modelData)
                            visible: tag.length > 0
                            Layout.fillWidth: false
                            Layout.minimumWidth: tagLbl.implicitWidth + 10
                            Layout.preferredWidth: tagLbl.implicitWidth + 10
                            height: 18; radius: 4
                            color: studio.palette.badgeBg
                            Text {
                                id: tagLbl
                                anchors.centerIn: parent
                                text: parent.tag
                                color: studio.palette.textSecondary
                                font.family: studio.monoFont
                                font.pixelSize: 9
                                font.weight: Font.DemiBold
                            }
                        }
                    }

                    MouseArea {
                        id: srcMa
                        anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: studio.toggleReference(index)
                    }
                }
            }

            // Trạng thái trống mời gọi tinh tế khi chưa thêm nguồn
            Rectangle {
                visible: studio.referencesList.length === 0
                Layout.fillWidth: true
                height: 60
                radius: DesignTokens.rMd
                color: emptyMa.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceAlt
                border.width: 1
                border.color: emptyMa.containsMouse ? studio.palette.borderStrong : studio.palette.border

                Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                ColumnLayout {
                    anchors.centerIn: parent
                    spacing: 4
                    IconGlyph { Layout.alignment: Qt.AlignHCenter; name: "upload"; width: 15; height: 15; strokeColor: studio.palette.textMuted }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "Thêm tài liệu, Excel, code"
                        color: studio.palette.textMuted
                        font.family: studio.sansFont
                        font.pixelSize: 11
                    }
                }
                MouseArea {
                    id: emptyMa
                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: dock.requestAddFiles()
                }
            }
        }

        // Chế độ xem nhanh Theme khi activeTab === 3 (tương thích kiểm thử & chuyển nhanh)
        ScrollView {
            visible: dock.activeTab === 3
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true
            ScrollBar.vertical: StudioScrollBar {}
            ColumnLayout {
                width: dock.width - 26; spacing: 8
                Text {
                    text: "THƯ VIỆN THEME"
                    color: studio.palette.textMuted
                    font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.9
                }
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

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

        // Nút mở nhanh Kỹ năng .md & Style Reference ở chân cột trái
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            StudioButton {
                Layout.fillWidth: true
                implicitHeight: 32
                text: "Kỹ năng (" + studio.skillsList.length + ")"
                iconName: "skills"
                variant: "secondary"
                fontSize: 11
                iconSize: 13
                onClicked: dock.requestOpenSettings(0)
            }
            StudioButton {
                implicitWidth: 32; implicitHeight: 32
                iconName: "palette"
                variant: "secondary"
                iconSize: 14
                tooltipText: "Style Reference & Thư viện 6 Theme"
                onClicked: dock.requestOpenSettings(1)
            }
        }
    }
}
