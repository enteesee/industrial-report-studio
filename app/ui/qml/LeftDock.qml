import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Cột trái gọn sạch: 4 Chế độ + Công cụ + Nguồn (hướng dẫn chuyển vào tooltip / nút ?)
Rectangle {
    id: dock
    objectName: "leftDock"
    color: studio.palette.surface

    // Giữ thuộc tính activeTab tương thích kiểm thử cũ (0=Mặc định, 3=Xem nhanh Theme)
    property int activeTab: 0
    property string activeView: "studio"
    signal requestAddFiles()
    signal requestLoadPptx()
    signal requestExportCsv()
    signal requestOpenSettings(int sectionIndex)
    signal requestViewChange(string viewName)

    function iconForSource(item) {
        var k = String(item.kind || "").toLowerCase()
        var r = String(item.role || "").toLowerCase()
        var ext = String(item.extension || "").toLowerCase()
        var n = String(item.original_filename || item.name || "").toLowerCase()
        if (k === "pptx" || ext === ".pptx" || n.endsWith(".pptx")) return "slide"
        if (r === "data" || ext === ".xlsx" || ext === ".xls" || ext === ".csv" || n.endsWith(".xlsx") || n.endsWith(".xls") || n.endsWith(".csv")) return "chart"
        if (k === "image" || r === "style_reference") return "image"
        if (k === "code" || r === "code") return "code"
        return "file"
    }

    function roleToneForSource(item) {
        var r = String(item.role || "").toLowerCase()
        if (studio.reportMode === "create_from_files" && r !== "style_reference") return "accent"
        if (r === "data") return "green"
        if (r === "style_reference") return "amber"
        return "neutral"
    }

    Rectangle {
        anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right
        width: 1; color: studio.palette.border
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 10; anchors.rightMargin: 10
        anchors.topMargin: 12; anchors.bottomMargin: 10
        spacing: 8

        // ==================== CHẾ ĐỘ (4 CHẾ ĐỘ — KHÔNG CHIP CHỮ THỪA) ====================
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2

            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 6; Layout.rightMargin: 2
                Layout.bottomMargin: 2
                Text {
                    Layout.fillWidth: true
                    text: "CHẾ ĐỘ"
                    color: studio.palette.textMuted
                    font.family: studio.sansFont
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    font.letterSpacing: 0.9
                }
                StudioHelpTip {
                    title: studio.modeMeta.title || "Chế độ làm việc"
                    text: (studio.modeMeta.short_desc || "") + (studio.modeMeta.steps_hint ? ("\n" + studio.modeMeta.steps_hint) : "")
                    iconSize: 12
                }
            }

            Repeater {
                model: [
                    { id: "edit_pptx", label: "Sửa slide", icon: "edit", tip: "Mở PPTX/ZIP gốc, chọn slide đích và duyệt Diff" },
                    { id: "create_from_files", label: "Tạo từ file", icon: "file", tip: "Tạo báo cáo bám dữ kiện từ Excel, Word, PDF, Code, ZIP" },
                    { id: "create_from_text", label: "Tạo từ mô tả", icon: "chat", tip: "Dựng báo cáo từ mục tiêu & ý tưởng (gắn thẻ [GIẢ ĐỊNH])" },
                    { id: "translate_pptx", label: "Dịch tài liệu", icon: "translate", tip: "Dịch PPTX/ZIP giữ layout, số liệu & mã thiết bị" },
                    { id: "create_video", label: "Video 3D 30s", icon: "play", tip: "Video kỹ thuật 30s: mô phỏng 3D dây chuyền/camera AI Vision, dashboard realtime" }
                ]
                Rectangle {
                    Layout.fillWidth: true
                    height: 32
                    radius: DesignTokens.rMd
                    property bool active: dock.activeView === "studio" && studio.reportMode === modelData.id
                    color: active
                           ? (modeMa.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
                           : (modeMa.pressed ? studio.palette.surfaceActive : (modeMa.containsMouse ? studio.palette.surfaceHover : "transparent"))
                    border.width: active ? 1 : 0
                    border.color: studio.palette.selectedBorder

                    Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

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
                        anchors.leftMargin: 11; anchors.rightMargin: 8
                        spacing: 8
                        IconGlyph {
                            name: modelData.icon
                            width: 14; height: 14
                            strokeColor: parent.parent.active ? studio.palette.selectedAccent : studio.palette.textMuted
                            strokeWidth: parent.parent.active ? 1.9 : 1.65
                        }
                        Text {
                            Layout.fillWidth: true
                            text: modelData.label
                            color: parent.parent.active ? studio.palette.selectedText : studio.palette.textSecondary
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
                        onClicked: {
                            studio.setReportMode(modelData.id)
                            dock.requestViewChange("studio")
                        }
                    }

                    ToolTip.visible: modeMa.containsMouse
                    ToolTip.delay: 450
                    ToolTip.text: modelData.tip
                }
            }

            // Hai công cụ trực tiếp: Chat AI & Nhật ký AI (không chip API/LOG)
            Text {
                text: "CÔNG CỤ"
                color: studio.palette.textMuted
                font.family: studio.sansFont
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 0.9
                Layout.leftMargin: 6
                Layout.topMargin: 6
                Layout.bottomMargin: 2
            }

            Repeater {
                model: [
                    { id: "chat", label: "Chat AI", icon: "chat", objName: "leftChatAiBtn", tip: "Kiểm thử API & model trực tiếp (streaming)" },
                    { id: "log", label: "Nhật ký AI", icon: "history", objName: "leftAiLogBtn", tip: "Theo dõi tiến trình & lịch sử gọi AI" }
                ]
                Rectangle {
                    objectName: modelData.objName
                    Layout.fillWidth: true
                    height: 30
                    radius: DesignTokens.rMd
                    property bool active: dock.activeView === modelData.id
                    property bool isLogRunning: modelData.id === "log" && studio.isAnyAiRunning
                    color: active
                           ? (toolMa.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
                           : (toolMa.pressed ? studio.palette.surfaceActive : (toolMa.containsMouse ? studio.palette.surfaceHover : "transparent"))
                    border.width: active ? 1 : (isLogRunning ? 1 : 0)
                    border.color: active ? studio.palette.selectedBorder : studio.palette.accentBorder

                    Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                    Rectangle {
                        visible: parent.active
                        width: 3; height: 15; radius: 1.5
                        anchors.left: parent.left; anchors.leftMargin: 3
                        anchors.verticalCenter: parent.verticalCenter
                        color: studio.palette.accent
                    }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 11; anchors.rightMargin: 8
                        spacing: 8
                        IconGlyph {
                            name: modelData.icon
                            width: 14; height: 14
                            strokeColor: (parent.parent.active || parent.parent.isLogRunning) ? studio.palette.selectedAccent : studio.palette.textMuted
                            strokeWidth: parent.parent.active ? 1.9 : 1.65
                        }
                        Text {
                            Layout.fillWidth: true
                            text: modelData.label
                            color: parent.parent.active ? studio.palette.selectedText : studio.palette.textSecondary
                            font.family: studio.sansFont
                            font.pixelSize: 12
                            font.weight: parent.parent.active ? Font.DemiBold : Font.Normal
                            elide: Text.ElideRight
                        }
                        Rectangle {
                            visible: parent.parent.isLogRunning
                            width: 7; height: 7; radius: 3.5
                            color: studio.palette.accent
                        }
                        Text {
                            visible: modelData.id === "log" && !parent.parent.isLogRunning && studio.aiLogTotalCount > 0
                            text: String(studio.aiLogTotalCount)
                            color: parent.parent.active ? studio.palette.selectedAccent : studio.palette.textMuted
                            font.family: studio.monoFont
                            font.pixelSize: 10
                            font.weight: Font.Medium
                        }
                    }

                    MouseArea {
                        id: toolMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: dock.requestViewChange(modelData.id)
                    }

                    ToolTip.visible: toolMa.containsMouse
                    ToolTip.delay: 450
                    ToolTip.text: modelData.tip
                }
            }
        }

        // Chỉ hiện cảnh báo gọn 1 dòng khi thiếu điều kiện bắt buộc (bỏ thẻ mô tả dài khi đã sẵn sàng)
        Rectangle {
            visible: dock.activeTab !== 3 && !studio.modeValidation.valid
            Layout.fillWidth: true
            height: 28
            radius: DesignTokens.rSm
            color: studio.palette.ragAmberSoft
            border.width: 1
            border.color: studio.palette.ragAmber

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 8; anchors.rightMargin: 6
                spacing: 6
                Rectangle {
                    width: 6; height: 6; radius: 3
                    color: studio.palette.ragAmber
                }
                Text {
                    Layout.fillWidth: true
                    text: studio.modeValidation.message || "Thiếu điều kiện"
                    color: studio.palette.ragAmber
                    font.family: studio.sansFont
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
            }

            MouseArea {
                id: warnMa
                anchors.fill: parent
                hoverEnabled: true
            }
            ToolTip.visible: warnMa.containsMouse
            ToolTip.delay: 250
            ToolTip.text: studio.modeValidation.message || ""
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

        // ==================== NGUỒN THAM CHIẾU / DỮ KIỆN ====================
        ColumnLayout {
            visible: dock.activeTab !== 3
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 7

            // Thẻ mở PPTX / ZIP gốc khi ở chế độ Sửa slide / Dịch tài liệu
            Rectangle {
                visible: studio.reportMode === "edit_pptx" || studio.reportMode === "translate_pptx"
                Layout.fillWidth: true
                height: 40
                radius: DesignTokens.rMd
                property bool hasPptx: Boolean(studio.modeValidation.has_pptx)
                color: pptxMa.containsMouse ? studio.palette.surfaceHover : (hasPptx ? studio.palette.surfaceRaised : studio.palette.accentSoft)
                border.width: 1
                border.color: hasPptx ? studio.palette.selectedBorder : studio.palette.accentBorder

                Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 9; anchors.rightMargin: 8
                    spacing: 7
                    IconGlyph {
                        Layout.fillWidth: false
                        name: "slide"; width: 14; height: 14
                        strokeColor: studio.palette.accentFg
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Text {
                            Layout.fillWidth: true
                            text: (studio.currentProject.source_pptx && (studio.currentProject.source_pptx.original_filename || studio.currentProject.source_pptx.filename))
                                  || "Mở PPTX / ZIP"
                            color: studio.palette.text
                            font.family: studio.sansFont
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            text: studio.modeValidation.has_pptx
                                  ? (studio.slideCount + " slide" + ((studio.currentProject.source_pptx && studio.currentProject.source_pptx.from_zip) ? " · ZIP" : ""))
                                  : "Bắt buộc"
                            color: studio.palette.textMuted
                            font.family: studio.sansFont
                            font.pixelSize: 10
                            elide: Text.ElideRight
                        }
                    }
                }
                MouseArea {
                    id: pptxMa
                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: dock.requestLoadPptx()
                }
                ToolTip.visible: pptxMa.containsMouse
                ToolTip.delay: 400
                ToolTip.text: (studio.currentProject.source_pptx && studio.currentProject.source_pptx.origin_label)
                              ? ("PPTX gốc (" + studio.currentProject.source_pptx.origin_label + ") — bấm để đổi")
                              : "Chọn tệp .pptx hoặc .zip chứa 1 PPTX"
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 4
                spacing: 4

                Text {
                    text: "NGUỒN"
                    color: studio.palette.textMuted
                    font.family: studio.sansFont
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    font.letterSpacing: 0.8
                }

                Rectangle {
                    visible: studio.reportMode === "create_from_files" && studio.modeValidation.factual_sources_count === 0
                    width: 5; height: 5; radius: 2.5
                    color: studio.palette.ragAmber
                }

                Rectangle {
                    visible: studio.referencesList.length > 0
                    height: 16
                    radius: 4
                    implicitWidth: cntTxt.implicitWidth + 8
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

                StudioHelpTip {
                    title: studio.modeMeta.sources_title || "Nguồn tham chiếu"
                    text: (studio.modeMeta.sources_empty_text || "Excel, CSV, Word, PDF, PPTX, Code, Ảnh hoặc .zip")
                          + "\n\n" + (studio.corporateZipHint || "")
                          + "\nĐọc trực tiếp tại chỗ / trong RAM, không copy file gốc."
                    iconSize: 12
                }

                StudioButton {
                    iconName: "plus"
                    variant: studio.reportMode === "create_from_files" && studio.referencesList.length === 0 ? "accentSoft" : "ghost"
                    implicitWidth: 22; implicitHeight: 22; iconSize: 13
                    tooltipText: "Thêm file hoặc .zip"
                    onClicked: dock.requestAddFiles()
                }
            }

            // Danh sách nguồn tham chiếu gọn sắc
            ListView {
                visible: studio.referencesList.length > 0
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 4
                model: studio.referencesList
                ScrollBar.vertical: StudioScrollBar {}

                delegate: Rectangle {
                    width: ListView.view.width
                    height: 44
                    radius: DesignTokens.rSm
                    color: srcMa.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceAlt
                    border.width: 1
                    border.color: modelData.enabled !== false ? studio.palette.borderSubtle : "transparent"
                    opacity: modelData.enabled !== false ? 1.0 : 0.48

                    Behavior on color { ColorAnimation { duration: DesignTokens.animInstant } }

                    MouseArea {
                        id: srcMa
                        anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: studio.toggleReference(index)
                    }

                    ToolTip.visible: srcMa.containsMouse
                    ToolTip.delay: 500
                    ToolTip.text: (modelData.original_filename || modelData.name || "Nguồn")
                                  + (modelData.origin_label ? (" · " + modelData.origin_label) : "")
                                  + "\nBấm để bật/tắt · Bấm nhãn vai trò để đổi"

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 7; anchors.rightMargin: 6
                        anchors.topMargin: 4; anchors.bottomMargin: 4
                        spacing: 2

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            IconGlyph {
                                name: dock.iconForSource(modelData)
                                width: 13; height: 13
                                strokeColor: modelData.enabled !== false ? studio.palette.textSecondary : studio.palette.textMuted
                            }
                            Text {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 40
                                text: modelData.original_filename || modelData.name || "Nguồn"
                                color: modelData.enabled !== false ? studio.palette.text : studio.palette.disabledText
                                font.family: studio.sansFont
                                font.pixelSize: 11
                                font.weight: Font.Medium
                                elide: Text.ElideRight
                            }
                            StudioButton {
                                iconName: "x"
                                variant: "ghost"
                                implicitWidth: 18; implicitHeight: 18; iconSize: 11
                                tooltipText: "Xóa nguồn"
                                onClicked: studio.removeReference(index)
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 4

                            Rectangle {
                                height: 15; radius: 4
                                implicitWidth: roleLbl.implicitWidth + 8
                                color: dock.roleToneForSource(modelData) === "accent"
                                       ? studio.palette.accentSoft
                                       : (dock.roleToneForSource(modelData) === "green"
                                          ? studio.palette.ragGreenSoft
                                          : (dock.roleToneForSource(modelData) === "amber" ? studio.palette.ragAmberSoft : studio.palette.badgeBg))
                                Text {
                                    id: roleLbl
                                    anchors.centerIn: parent
                                    text: studio.getModeRoleLabelForMode(modelData.role || "primary", studio.reportMode)
                                    color: dock.roleToneForSource(modelData) === "accent"
                                           ? studio.palette.accentFg
                                           : (dock.roleToneForSource(modelData) === "green"
                                              ? studio.palette.ragGreen
                                              : (dock.roleToneForSource(modelData) === "amber" ? studio.palette.ragAmber : studio.palette.textSecondary))
                                    font.family: studio.sansFont
                                    font.pixelSize: 9
                                    font.weight: Font.DemiBold
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: studio.cycleReferenceRole(index)
                                }
                            }

                            Text {
                                visible: Boolean(modelData.from_zip || modelData.origin_label)
                                Layout.fillWidth: true
                                text: modelData.archive_name || "ZIP"
                                color: studio.palette.textMuted
                                font.family: studio.monoFont
                                font.pixelSize: 9
                                elide: Text.ElideMiddle
                            }

                            Item { visible: !Boolean(modelData.from_zip || modelData.origin_label); Layout.fillWidth: true }
                        }
                    }
                }
            }

            // Trạng thái trống siêu gọn (1 dòng + icon, chi tiết ở tooltip)
            Rectangle {
                visible: studio.referencesList.length === 0
                Layout.fillWidth: true
                height: 62
                radius: DesignTokens.rMd
                color: emptyMa.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceAlt
                border.width: 1
                border.color: studio.reportMode === "create_from_files"
                              ? studio.palette.accentBorder
                              : (emptyMa.containsMouse ? studio.palette.borderStrong : studio.palette.border)

                Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                ColumnLayout {
                    anchors.centerIn: parent
                    spacing: 4
                    IconGlyph {
                        Layout.alignment: Qt.AlignHCenter
                        name: "upload"; width: 15; height: 15
                        strokeColor: studio.reportMode === "create_from_files" ? studio.palette.accentFg : studio.palette.textMuted
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: studio.reportMode === "create_from_files" ? "Nạp file / .zip" : "Thêm file / .zip"
                        color: studio.reportMode === "create_from_files" ? studio.palette.text : studio.palette.textMuted
                        font.family: studio.sansFont
                        font.pixelSize: 11
                        font.weight: studio.reportMode === "create_from_files" ? Font.Medium : Font.Normal
                    }
                }
                MouseArea {
                    id: emptyMa
                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: dock.requestAddFiles()
                }
                ToolTip.visible: emptyMa.containsMouse
                ToolTip.delay: 350
                ToolTip.text: (studio.modeMeta.sources_empty_text || "Thêm Excel, Word, PDF, PPTX, Code, Ảnh hoặc .zip")
                              + "\n" + (studio.corporateZipHint || "")
            }

            Item { visible: studio.referencesList.length === 0; Layout.fillHeight: true }
        }

        // Chế độ xem nhanh Theme khi activeTab === 3 (tương thích kiểm thử)
        ScrollView {
            visible: dock.activeTab === 3
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true
            ScrollBar.vertical: StudioScrollBar {}
            ColumnLayout {
                width: dock.width - 24; spacing: 8
                Text {
                    text: "THEME"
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

        // Chân cột trái: Kỹ năng + Theme
        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            StudioButton {
                Layout.fillWidth: true
                implicitHeight: 30
                text: "Kỹ năng (" + studio.skillsList.length + ")"
                iconName: "skills"
                variant: "secondary"
                fontSize: 11
                iconSize: 13
                tooltipText: "Quản lý Kỹ năng .md (Agent Skills)"
                onClicked: dock.requestOpenSettings(0)
            }
            StudioButton {
                implicitWidth: 30; implicitHeight: 30
                iconName: "palette"
                variant: "secondary"
                iconSize: 14
                tooltipText: "Thư viện Theme & Tạo từ PPTX"
                onClicked: dock.requestOpenSettings(1)
            }
        }
    }
}
