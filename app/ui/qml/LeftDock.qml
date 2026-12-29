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
        anchors.leftMargin: 11; anchors.rightMargin: 11
        anchors.topMargin: 12; anchors.bottomMargin: 10
        spacing: 9

        // ==================== CHẾ ĐỘ (4 CHẾ ĐỘ NGANG HÀNG) ====================
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2

            Text {
                text: "CHẾ ĐỘ LÀM VIỆC"
                color: studio.palette.textMuted
                font.family: studio.sansFont
                font.pixelSize: 10
                font.weight: Font.DemiBold
                font.letterSpacing: 0.9
                Layout.leftMargin: 6
                Layout.bottomMargin: 3
            }

            Repeater {
                model: [
                    { id: "edit_pptx", label: "Sửa slide", badge: "PATCH", icon: "edit" },
                    { id: "create_from_files", label: "Tạo từ file", badge: "DATA", icon: "file" },
                    { id: "create_from_text", label: "Tạo từ mô tả", badge: "IDEA", icon: "chat" },
                    { id: "translate_pptx", label: "Dịch tài liệu", badge: "LANG", icon: "translate" }
                ]
                Rectangle {
                    Layout.fillWidth: true
                    height: 34
                    radius: DesignTokens.rMd
                    property bool active: dock.activeView === "studio" && studio.reportMode === modelData.id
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
                        Text {
                            text: modelData.badge
                            color: parent.parent.active ? studio.palette.selectedAccent : studio.palette.textMuted
                            font.family: studio.monoFont
                            font.pixelSize: 9
                            font.weight: parent.parent.active ? Font.Bold : Font.Medium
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
                }
            }

            // Hai mục tiện ích trực tiếp: Chat AI (test API) & Nhật ký AI
            Text {
                text: "KIỂM THỬ & NHẬT KÝ"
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
                    { id: "chat", label: "Chat AI", badge: "API", icon: "chat", objName: "leftChatAiBtn" },
                    { id: "log", label: "Nhật ký AI", badge: "LOG", icon: "history", objName: "leftAiLogBtn" }
                ]
                Rectangle {
                    objectName: modelData.objName
                    Layout.fillWidth: true
                    height: 32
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
                            text: modelData.id === "log"
                                  ? (studio.isAnyAiRunning ? "LIVE" : String(studio.aiLogTotalCount))
                                  : modelData.badge
                            color: (parent.parent.active || parent.parent.isLogRunning) ? studio.palette.selectedAccent : studio.palette.textMuted
                            font.family: studio.monoFont
                            font.pixelSize: 9
                            font.weight: (parent.parent.active || parent.parent.isLogRunning) ? Font.Bold : Font.Medium
                        }
                    }

                    MouseArea {
                        id: toolMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: dock.requestViewChange(modelData.id)
                    }
                }
            }
        }

        // ==================== THẺ HƯỚNG DẪN & TRẠNG THÁI RIÊNG THEO CHẾ ĐỘ ====================
        Rectangle {
            visible: dock.activeTab !== 3
            Layout.fillWidth: true
            implicitHeight: modeGuideCol.implicitHeight + 14
            radius: DesignTokens.rMd
            color: studio.modeValidation.valid ? studio.palette.surfaceRaised : studio.palette.ragAmberSoft
            border.width: 1
            border.color: studio.modeValidation.valid ? studio.palette.border : studio.palette.ragAmber

            ColumnLayout {
                id: modeGuideCol
                anchors.left: parent.left; anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 8
                spacing: 4

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Rectangle {
                        width: 7; height: 7; radius: 3.5
                        color: studio.modeValidation.valid ? studio.palette.ragGreen : studio.palette.ragAmber
                    }
                    Text {
                        Layout.fillWidth: true
                        text: studio.modeMeta.title || "Chế độ làm việc"
                        color: studio.modeValidation.valid ? studio.palette.text : studio.palette.ragAmber
                        font.family: studio.sansFont
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                }

                Text {
                    Layout.fillWidth: true
                    text: studio.modeValidation.valid
                          ? (studio.modeValidation.ready_summary || studio.modeMeta.short_desc)
                          : (studio.modeValidation.message || studio.modeMeta.short_desc)
                    color: studio.modeValidation.valid ? studio.palette.textSecondary : studio.palette.ragAmber
                    font.family: studio.sansFont
                    font.pixelSize: 10
                    wrapMode: Text.Wrap
                    lineHeight: 1.25
                    maximumLineCount: 3
                    elide: Text.ElideRight
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

        // ==================== NGUỒN THAM CHIẾU / DỮ KIỆN (ĐỔI VAI TRÒ THEO CHẾ ĐỘ) ====================
        ColumnLayout {
            visible: dock.activeTab !== 3
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 7

            // Thẻ mở PPTX / ZIP chứa PPTX khi ở chế độ Sửa slide / Dịch tài liệu
            Rectangle {
                visible: studio.reportMode === "edit_pptx" || studio.reportMode === "translate_pptx"
                Layout.fillWidth: true
                height: 44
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
                        name: "slide"; width: 15; height: 15
                        strokeColor: studio.palette.accentFg
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Text {
                            Layout.fillWidth: true
                            text: (studio.currentProject.source_pptx && (studio.currentProject.source_pptx.original_filename || studio.currentProject.source_pptx.filename))
                                  || "Mở .pptx hoặc .zip chứa PPTX"
                            color: studio.palette.text
                            font.family: studio.sansFont
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            text: (studio.currentProject.source_pptx && studio.currentProject.source_pptx.from_zip)
                                  ? ("Bắt buộc · " + (studio.currentProject.source_pptx.origin_label || "từ ZIP"))
                                  : (studio.modeValidation.has_pptx ? ("PPTX gốc · " + studio.slidesList.length + " slide") : "Bắt buộc cho chế độ này")
                            color: studio.palette.textMuted
                            font.family: studio.sansFont
                            font.pixelSize: 10
                            elide: Text.ElideMiddle
                        }
                    }
                    Rectangle {
                        visible: Boolean(studio.currentProject.source_pptx && studio.currentProject.source_pptx.from_zip)
                        height: 17; radius: 4
                        implicitWidth: zipTagTxt.implicitWidth + 8
                        color: studio.palette.accentSoft
                        border.width: 1; border.color: studio.palette.accentBorder
                        Text {
                            id: zipTagTxt
                            anchors.centerIn: parent
                            text: "ZIP"
                            color: studio.palette.accentFg
                            font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold
                        }
                    }
                }
                MouseArea {
                    id: pptxMa
                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: dock.requestLoadPptx()
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 3
                spacing: 5

                Text {
                    Layout.fillWidth: true
                    text: studio.modeMeta.sources_title || "NGUỒN THAM CHIẾU"
                    color: studio.palette.textMuted
                    font.family: studio.sansFont
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    font.letterSpacing: 0.7
                    elide: Text.ElideRight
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

                StudioButton {
                    iconName: "plus"
                    variant: studio.reportMode === "create_from_files" && studio.referencesList.length === 0 ? "accentSoft" : "ghost"
                    implicitWidth: 24; implicitHeight: 24; iconSize: 14
                    tooltipText: "Thêm tài liệu, Excel, code, ảnh hoặc gói .zip"
                    onClicked: dock.requestAddFiles()
                }
            }

            // Danh sách nguồn tham chiếu: hiện tên, nguồn gốc 'trong file.zip' & vai trò rõ theo chế độ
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
                    height: 46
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

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 7; anchors.rightMargin: 6
                        anchors.topMargin: 5; anchors.bottomMargin: 5
                        spacing: 3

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
                                tooltipText: "Xóa nguồn này"
                                onClicked: studio.removeReference(index)
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 4

                            // Nhãn vai trò nguồn theo chế độ (bấm để đổi nhanh vai trò)
                            Rectangle {
                                height: 16; radius: 4
                                implicitWidth: roleLbl.implicitWidth + 9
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

                            // Nhãn nguồn gốc 'trong file.zip' nếu nạp từ gói nén ZIP
                            Text {
                                visible: Boolean(modelData.from_zip || modelData.origin_label)
                                Layout.fillWidth: true
                                text: modelData.origin_label || ("trong " + (modelData.archive_name || "file.zip"))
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

            // Trạng thái trống khác biệt theo từng chế độ + nút nạp đa định dạng
            Rectangle {
                visible: studio.referencesList.length === 0
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 74
                Layout.maximumHeight: 112
                radius: DesignTokens.rMd
                color: emptyMa.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceAlt
                border.width: 1
                border.color: studio.reportMode === "create_from_files"
                              ? studio.palette.accentBorder
                              : (emptyMa.containsMouse ? studio.palette.borderStrong : studio.palette.border)

                Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 4
                    Item { Layout.fillHeight: true }
                    IconGlyph {
                        Layout.alignment: Qt.AlignHCenter
                        name: "upload"; width: 15; height: 15
                        strokeColor: studio.reportMode === "create_from_files" ? studio.palette.accentFg : studio.palette.textMuted
                    }
                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        text: studio.modeMeta.sources_empty_text || "Thêm tài liệu, Excel, code, ảnh hoặc .zip"
                        color: studio.reportMode === "create_from_files" ? studio.palette.text : studio.palette.textMuted
                        font.family: studio.sansFont
                        font.pixelSize: 10
                        wrapMode: Text.Wrap
                        lineHeight: 1.25
                    }
                    Item { Layout.fillHeight: true }
                }
                MouseArea {
                    id: emptyMa
                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: dock.requestAddFiles()
                }
            }

            Item { visible: studio.referencesList.length === 0; Layout.fillHeight: true }

            // Ghi chú hữu ích cho máy công ty chặn đuôi Office
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: zipTipTxt.implicitHeight + 10
                radius: DesignTokens.rSm
                color: studio.palette.badgeBg
                Text {
                    id: zipTipTxt
                    anchors.fill: parent
                    anchors.margins: 5
                    text: studio.corporateZipHint
                    color: studio.palette.textSecondary
                    font.family: studio.sansFont
                    font.pixelSize: 10
                    wrapMode: Text.Wrap
                    lineHeight: 1.2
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
                tooltipText: "Tạo theme từ PPTX & Thư viện Theme"
                onClicked: dock.requestOpenSettings(1)
            }
        }
    }
}
