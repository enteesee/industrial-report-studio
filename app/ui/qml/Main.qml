import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Window

// Industrial Report Studio — Desktop UI 2026 (Linear/Raycast × ISA-101, Inter + JetBrains Mono, 100% custom controls)
ApplicationWindow {
    id: win
    visible: true
    width: 1360
    height: 820
    minimumWidth: 740
    minimumHeight: 540
    title: "Industrial Report Studio — " + studio.currentProjectName
    color: studio.palette.bg

    // Nạp trực tiếp bộ font đóng gói chính thức (Inter + JetBrains Mono OFL 1.1) qua FontLoader
    Component.onCompleted: DesignTokens.reduceMotion = studio.reduceMotion
    FontLoader { source: bundledFontsUrl + "/BeVietnamPro-Regular.ttf" }
    FontLoader { source: bundledFontsUrl + "/BeVietnamPro-Medium.ttf" }
    FontLoader { source: bundledFontsUrl + "/BeVietnamPro-SemiBold.ttf" }
    FontLoader { source: bundledFontsUrl + "/BeVietnamPro-Bold.ttf" }
    FontLoader { source: bundledFontsUrl + "/Inter-Regular.ttf" }
    FontLoader { source: bundledFontsUrl + "/Inter-Medium.ttf" }
    FontLoader { source: bundledFontsUrl + "/Inter-SemiBold.ttf" }
    FontLoader { source: bundledFontsUrl + "/Inter-Bold.ttf" }
    FontLoader { source: bundledFontsUrl + "/JetBrainsMono-Regular.ttf" }
    FontLoader { source: bundledFontsUrl + "/JetBrainsMono-Medium.ttf" }
    FontLoader { source: bundledFontsUrl + "/JetBrainsMono-SemiBold.ttf" }
    FontLoader { source: bundledFontsUrl + "/JetBrainsMono-Bold.ttf" }

    property bool showRightInspector: width >= 880
    property bool showEditorPanel: false
    property bool showPromptPresets: false
    property bool isCompactWindow: width <= 960 || height <= 640
    property string toastMessage: ""
    property string toastLevel: "info"

    onWidthChanged: {
        if (width >= 960) showRightInspector = true
    }

    Connections {
        target: studio
        function onToastEmitted(level, message) {
            win.toastLevel = level
            win.toastMessage = message
            toastTimer.restart()
        }
    }

    Timer { id: toastTimer; interval: 3800; onTriggered: win.toastMessage = "" }

    // Phím tắt chuyên nghiệp
    Shortcut { sequence: "Ctrl+S"; onActivated: studio.saveCurrentProject(false) }
    Shortcut { sequence: "Ctrl+Return"; onActivated: if (!studio.isRunning) studio.runWithPrompt(freePromptInput.text) }
    Shortcut { sequence: "Ctrl+Z"; onActivated: studio.undo() }
    Shortcut { sequence: "Ctrl+Y"; onActivated: studio.redo() }

    // Hộp thoại Cài đặt / Kỹ năng .md / Style Reference / API / Glossary
    SettingsDrawer { id: settingsDrawer }

    // Hộp thoại hệ thống chọn file & thư mục
    FileDialog {
        id: addFilesDialog
        title: "Chọn tệp tham chiếu (tài liệu, Excel, code, ảnh mẫu)"
        fileMode: FileDialog.OpenFiles
        nameFilters: [
            "Tài liệu, Code & Ảnh (*.txt *.md *.csv *.xlsx *.docx *.pdf *.pptx *.png *.jpg *.jpeg *.webp *.py *.js *.ts *.java *.c *.cpp *.cs *.html *.css *.json *.yaml *.yml *.toml *.sql *.sh)",
            "Tất cả (*.*)"
        ]
        onAccepted: studio.addReferenceFiles(selectedFiles)
    }

    FileDialog {
        id: openPptxDialog
        title: "Chọn tệp PowerPoint (.pptx) gốc"
        fileMode: FileDialog.OpenFile
        nameFilters: ["PowerPoint (*.pptx)"]
        onAccepted: studio.loadExistingPptx(selectedFile)
    }

    FolderDialog {
        id: exportFolderDialog
        title: "Chọn thư mục xuất báo cáo (" + String(studio.reportSettings.export_format || "pptx").toUpperCase() + ")"
        onAccepted: studio.exportReport(selectedFolder)
    }

    FileDialog {
        id: exportCsvDialog
        title: "Xuất lịch sử Token (.csv)"
        fileMode: FileDialog.SaveFile
        defaultSuffix: "csv"
        nameFilters: ["CSV (*.csv)"]
        onAccepted: studio.exportUsageCsvTo(selectedFile)
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ==================== TOP BAR 2026 GỌN TINH ====================
        Rectangle {
            Layout.fillWidth: true
            height: win.isCompactWindow ? 44 : 48
            color: studio.palette.surface

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 14
                anchors.rightMargin: 14
                spacing: 8

                // Monogram IR cam công nghiệp tinh tế (không icon AI/sparkle/robot)
                Rectangle {
                    width: 26; height: 26; radius: 7
                    color: studio.palette.accent
                    Rectangle {
                        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                        anchors.margins: 1; height: 1; radius: 7
                        color: Qt.rgba(1, 1, 1, 0.25)
                    }
                    Text {
                        anchors.centerIn: parent
                        text: "IR"
                        color: studio.palette.accentText
                        font.family: studio.monoFont
                        font.pixelSize: 11
                        font.weight: Font.Bold
                        font.letterSpacing: -0.3
                    }
                }

                Text {
                    text: "REPORT STUDIO"
                    color: studio.palette.text
                    font.family: studio.sansFont
                    font.pixelSize: 12
                    font.weight: Font.Bold
                    font.letterSpacing: 0.7
                }

                // Divider mảnh
                Rectangle {
                    visible: win.width >= 820
                    width: 1; height: 16
                    color: studio.palette.border
                    Layout.leftMargin: 2; Layout.rightMargin: 2
                }

                // Bộ chọn dự án tùy biến hoàn toàn (không mũi tên ComboBox mặc định)
                StudioDropdown {
                    visible: win.width >= 820
                    Layout.preferredWidth: Math.min(250, Math.max(150, win.width * 0.21))
                    compact: true
                    ghost: true
                    model: studio.projectsList
                    textRole: "name"
                    popupMinWidth: 240
                    currentIndex: {
                        for (var i = 0; i < studio.projectsList.length; i++)
                            if (studio.projectsList[i].id === studio.currentProjectId) return i
                        return 0
                    }
                    onActivated: function(idx) {
                        if (idx >= 0 && idx < studio.projectsList.length)
                            studio.openProject(studio.projectsList[idx].id)
                    }
                }

                Item { Layout.fillWidth: true }

                // Undo / Redo nhanh (khi cửa sổ rộng)
                RowLayout {
                    visible: win.width >= 1080
                    spacing: 2
                    StudioButton {
                        iconName: "undo"
                        variant: "ghost"
                        implicitHeight: 28; implicitWidth: 28; iconSize: 14
                        enabled: studio.canUndo
                        tooltipText: "Hoàn tác (Ctrl+Z)"
                        onClicked: studio.undo()
                    }
                    StudioButton {
                        iconName: "redo"
                        variant: "ghost"
                        implicitHeight: 28; implicitWidth: 28; iconSize: 14
                        enabled: studio.canRedo
                        tooltipText: "Làm lại (Ctrl+Y)"
                        onClicked: studio.redo()
                    }
                }

                // Nút Sửa slide (mở SlideEditor)
                StudioButton {
                    visible: win.width >= 860
                    text: win.showEditorPanel ? "Ẩn sửa" : "Sửa slide"
                    iconName: "edit"
                    variant: win.showEditorPanel ? "accentSoft" : "secondary"
                    active: win.showEditorPanel
                    implicitHeight: 28
                    iconSize: 12
                    fontSize: 11
                    horizontalPadding: 10
                    onClicked: win.showEditorPanel = !win.showEditorPanel
                }

                // Trạng thái Model Pill tinh tế
                Rectangle {
                    height: 26
                    radius: DesignTokens.rSm
                    implicitWidth: modelRow.implicitWidth + 16
                    color: studio.palette.surfaceAlt
                    border.width: 1
                    border.color: studio.palette.border

                    RowLayout {
                        id: modelRow
                        anchors.centerIn: parent
                        spacing: 6
                        Rectangle {
                            width: 7; height: 7; radius: 3.5
                            color: studio.isRunning
                                   ? studio.palette.accent
                                   : (studio.appConfig.has_api_key ? studio.palette.ragGreen : studio.palette.ragAmber)
                        }
                        Text {
                            text: studio.appConfig.model || "qwen3.8-flash"
                            color: studio.palette.textSecondary
                            font.family: studio.monoFont
                            font.pixelSize: 11
                            font.weight: Font.Medium
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: { settingsDrawer.activeSection = 2; settingsDrawer.open() }
                    }
                }

                // Nút Cài đặt & Kỹ năng .md
                StudioButton {
                    iconName: "settings"
                    variant: "ghost"
                    implicitHeight: 28; implicitWidth: 28; iconSize: 15
                    tooltipText: "Cài đặt, Kỹ năng .md, Style Reference & API"
                    onClicked: { settingsDrawer.activeSection = 0; settingsDrawer.open() }
                }

                // Chuyển Sáng / Tối
                StudioButton {
                    iconName: studio.uiTheme === "dark" ? "sun" : "moon"
                    variant: "ghost"
                    implicitHeight: 28; implicitWidth: 28; iconSize: 15
                    tooltipText: studio.uiTheme === "dark" ? "Chuyển giao diện Sáng" : "Chuyển giao diện Tối"
                    onClicked: studio.toggleUiTheme()
                }

                // Bật/tắt thanh Cài đặt phải khi cửa sổ hẹp
                StudioButton {
                    visible: win.width < 960
                    iconName: "panel"
                    variant: win.showRightInspector ? "accentSoft" : "ghost"
                    implicitHeight: 28; implicitWidth: 28; iconSize: 15
                    tooltipText: "Bật / tắt bảng Cài đặt phải"
                    onClicked: win.showRightInspector = !win.showRightInspector
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }

        // ==================== KHÔNG GIAN LÀM VIỆC 3 CỘT CÂN ĐỐI ====================
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // Cột trái: 4 Chế độ + Nguồn tham chiếu
            LeftDock {
                id: leftDock
                Layout.preferredWidth: win.width >= 1160 ? 228 : (win.width >= 940 ? 204 : 186)
                Layout.fillHeight: true
                onRequestAddFiles: addFilesDialog.open()
                onRequestLoadPptx: openPptxDialog.open()
                onRequestExportCsv: exportCsvDialog.open()
                onRequestOpenSettings: function(sec) {
                    settingsDrawer.activeSection = sec
                    settingsDrawer.open()
                }
            }

            // Cột giữa: Sân khấu Slide làm tâm điểm thị giác + Prompt Bar + Filmstrip
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: win.isCompactWindow ? 12 : 20
                Layout.rightMargin: win.isCompactWindow ? 12 : 20
                Layout.topMargin: win.isCompactWindow ? 10 : 14
                Layout.bottomMargin: win.isCompactWindow ? 8 : 12
                spacing: win.isCompactWindow ? 8 : 11

                // Tiêu đề slide + Nút Khung mẫu + Nút Chạy AI
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3

                        Text {
                            Layout.fillWidth: true
                            text: studio.selectedSlide.title || studio.currentProjectName
                            color: studio.palette.text
                            font.family: studio.sansFont
                            font.pixelSize: win.isCompactWindow ? 14 : 16
                            font.weight: Font.DemiBold
                            font.letterSpacing: -0.25
                            elide: Text.ElideRight
                        }

                        RowLayout {
                            spacing: 6
                            Text {
                                text: "Slide " + (studio.selectedSlideIndex + 1) + " / " + Math.max(1, studio.slidesList.length)
                                color: studio.palette.textSecondary
                                font.family: studio.monoFont
                                font.pixelSize: 11
                                font.weight: Font.Medium
                            }
                            Text { text: "·"; color: studio.palette.textMuted; font.pixelSize: 11 }
                            StudioChip {
                                text: String(studio.selectedSlide.layout || "agenda").toUpperCase()
                                monospace: true
                                tone: "neutral"
                                implicitHeight: 19
                            }
                            Text {
                                visible: !win.isCompactWindow
                                text: studio.isRunning ? ("Đang chạy: " + studio.currentStep) : "Live view"
                                color: studio.isRunning ? studio.palette.accentFg : studio.palette.textMuted
                                font.family: studio.sansFont
                                font.pixelSize: 11
                            }
                        }
                    }

                    StudioButton {
                        visible: win.width >= 900 && !studio.isRunning
                        text: "Khung mẫu"
                        iconName: "grid"
                        variant: "secondary"
                        implicitHeight: win.isCompactWindow ? 30 : 34
                        fontSize: 12
                        onClicked: studio.generateDemoPlan()
                    }

                    StudioButton {
                        text: studio.isRunning ? "Dừng" : (studio.reportMode === "translate_pptx" ? "Dịch PPTX" : "Chạy AI")
                        iconName: studio.isRunning ? "stop" : "play"
                        variant: studio.isRunning ? "danger" : "primary"
                        implicitHeight: win.isCompactWindow ? 30 : 34
                        fontSize: 12
                        horizontalPadding: win.isCompactWindow ? 12 : 16
                        onClicked: {
                            if (studio.isRunning) studio.stopPipeline()
                            else studio.runWithPrompt(freePromptInput.text)
                        }
                    }
                }

                // Khung Sân khấu Slide Preview (tối ưu tỷ lệ, giảm tối đa khoảng đen thừa)
                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 210
                    radius: DesignTokens.rLg
                    color: studio.palette.stageBg
                    border.width: 1
                    border.color: studio.palette.border

                    SlidePreview {
                        anchors.fill: parent
                        anchors.margins: win.isCompactWindow ? 6 : 10
                        slideData: studio.selectedSlide
                        slideTheme: studio.activeSlideTheme
                        slideIndex: studio.selectedSlideIndex
                        totalSlides: studio.slidesList.length
                        isProcessing: studio.selectedSlideIndex === studio.currentProcessingSlide
                        slideSizeKey: studio.reportSettings.slide_size || "16:9"
                    }
                }

                // Ô PROMPT TỰ DO HIỆN ĐẠI CÓ FOCUS RING (SPEC 19)
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6

                    Item {
                        Layout.fillWidth: true
                        height: win.isCompactWindow ? 40 : 44

                        // Focus ring chuẩn WCAG 2.1 SC 1.4.11
                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: -2
                            radius: DesignTokens.rLg + 2
                            color: "transparent"
                            border.width: freePromptInput.activeFocus ? 2 : 0
                            border.color: studio.palette.focusRing
                            Behavior on border.width { NumberAnimation { duration: DesignTokens.animFast } }
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: DesignTokens.rLg
                            color: studio.palette.surfaceRaised
                            border.width: 1
                            border.color: freePromptInput.activeFocus ? studio.palette.focusRing : studio.palette.border
                            Behavior on border.color { ColorAnimation { duration: DesignTokens.animFast } }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 12
                                anchors.rightMargin: 8
                                spacing: 8

                                IconGlyph {
                                    name: "terminal"
                                    width: 15; height: 15
                                    strokeColor: freePromptInput.activeFocus ? studio.palette.accentFg : studio.palette.textMuted
                                }

                                TextField {
                                    id: freePromptInput
                                    Layout.fillWidth: true
                                    text: studio.userPrompt
                                    placeholderText: studio.reportMode === "translate_pptx"
                                        ? "Prompt tự do (không bắt buộc) — vd: giữ nguyên thuật ngữ SCADA, văn phong ngắn gọn..."
                                        : "Prompt tự do (không bắt buộc) — vd: sửa slide này theo code mới, viết thành hướng dẫn..."
                                    color: studio.palette.text
                                    placeholderTextColor: studio.palette.textMuted
                                    selectionColor: DesignTokens.withAlpha(studio.palette.accent, 0.3)
                                    font.family: studio.sansFont
                                    font.pixelSize: win.isCompactWindow ? 12 : 13
                                    background: Item {}
                                    onEditingFinished: studio.setUserPrompt(text)
                                    onAccepted: studio.runWithPrompt(text)
                                }

                                StudioButton {
                                    text: "Mẫu"
                                    variant: win.showPromptPresets ? "accentSoft" : "ghost"
                                    implicitHeight: 28
                                    fontSize: 11
                                    horizontalPadding: 9
                                    tooltipText: "Chọn mẫu lệnh sửa sẵn"
                                    onClicked: win.showPromptPresets = !win.showPromptPresets
                                }

                                StudioButton {
                                    text: "Gửi"
                                    iconName: "send"
                                    variant: "accentSoft"
                                    implicitHeight: 28
                                    iconSize: 12
                                    fontSize: 12
                                    horizontalPadding: 10
                                    onClicked: studio.runWithPrompt(freePromptInput.text)
                                }
                            }
                        }
                    }

                    // Dải chip mẫu lệnh sửa sẵn (collapsible)
                    Flow {
                        visible: win.showPromptPresets
                        Layout.fillWidth: true
                        spacing: 6
                        Repeater {
                            model: studio.promptPresetsList
                            StudioChip {
                                text: modelData.name || ""
                                clickable: true
                                onClicked: {
                                    freePromptInput.text = modelData.prompt || ""
                                    studio.setUserPrompt(freePromptInput.text)
                                    win.showPromptPresets = false
                                }
                            }
                        }
                    }
                }

                // Thanh LIVE gọn + Điều hướng slide filmstrip
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Rectangle {
                        height: 20
                        radius: 4
                        implicitWidth: liveTag.implicitWidth + 12
                        color: studio.palette.accentSoft
                        border.width: 1
                        border.color: studio.palette.accentBorder
                        Text {
                            id: liveTag
                            anchors.centerIn: parent
                            text: "LIVE"
                            color: studio.palette.accentFg
                            font.family: studio.monoFont
                            font.pixelSize: 9
                            font.weight: Font.Bold
                            font.letterSpacing: 0.6
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: (studio.isRunning ? ("Đang xử lý slide " + (studio.currentProcessingSlide + 1)) : studio.statusMessage)
                              + (studio.referencesList.length > 0 ? "  ·  " + studio.referencesList.length + " nguồn" : "")
                              + (studio.qaReport && studio.qaReport.score !== undefined ? ("  ·  QC " + studio.qaReport.score + "/100") : "")
                        color: studio.palette.textMuted
                        font.family: studio.sansFont
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }

                    // Điều hướng slide gọn đẹp (Prev + cửa sổ trang + Next)
                    RowLayout {
                        spacing: 4

                        StudioButton {
                            iconName: "chevron-left"
                            variant: "ghost"
                            implicitWidth: 24; implicitHeight: 24; iconSize: 13
                            enabled: studio.selectedSlideIndex > 0
                            onClicked: studio.selectSlide(studio.selectedSlideIndex - 1)
                        }

                        Repeater {
                            model: {
                                var total = studio.slidesList.length
                                var maxShow = win.isCompactWindow ? 5 : 8
                                var start = Math.max(0, Math.min(studio.selectedSlideIndex - Math.floor(maxShow / 2), total - maxShow))
                                var arr = []
                                for (var i = start; i < Math.min(total, start + maxShow); i++) arr.push(i)
                                return arr
                            }
                            Rectangle {
                                width: 28; height: 22; radius: 5
                                property bool active: modelData === studio.selectedSlideIndex
                                color: active
                                       ? (navMa.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
                                       : (navMa.pressed ? studio.palette.surfaceActive : (navMa.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceAlt))
                                border.width: 1
                                border.color: active ? studio.palette.selectedBorder : studio.palette.border
                                Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }
                                Text {
                                    anchors.centerIn: parent
                                    text: String(modelData + 1)
                                    color: active ? studio.palette.selectedAccent : studio.palette.textSecondary
                                    font.family: studio.monoFont
                                    font.pixelSize: 10
                                    font.weight: active ? Font.Bold : Font.Medium
                                }
                                MouseArea {
                                    id: navMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: studio.selectSlide(modelData)
                                }
                            }
                        }

                        StudioButton {
                            iconName: "chevron-right"
                            variant: "ghost"
                            implicitWidth: 24; implicitHeight: 24; iconSize: 13
                            enabled: studio.selectedSlideIndex + 1 < studio.slidesList.length
                            onClicked: studio.selectSlide(studio.selectedSlideIndex + 1)
                        }
                    }
                }

                // Khung sửa slide chi tiết (ẩn mặc định; mở khi bấm Sửa slide)
                SlideEditor {
                    visible: win.showEditorPanel
                    Layout.fillWidth: true
                    Layout.preferredHeight: 210
                }
            }

            // Cột phải: Cấu hình báo cáo + Thẻ tóm tắt cân đối + Ngân sách Token + Xuất báo cáo
            RightInspector {
                visible: win.showRightInspector
                Layout.preferredWidth: win.width >= 1180 ? 264 : (win.width >= 960 ? 236 : 216)
                Layout.fillHeight: true
                compactMode: win.isCompactWindow
                onRequestExport: exportFolderDialog.open()
                onRequestOpenSettings: function(sec) {
                    settingsDrawer.activeSection = sec
                    settingsDrawer.open()
                }
            }
        }
    }

    // Toast tinh tế góc dưới phải
    Rectangle {
        visible: win.toastMessage.length > 0
        anchors.bottom: parent.bottom; anchors.right: parent.right
        anchors.bottomMargin: 16; anchors.rightMargin: 18
        width: Math.min(390, toastRow.implicitWidth + 24)
        height: Math.max(36, toastTxt.implicitHeight + 16)
        radius: DesignTokens.rMd
        color: studio.palette.surfaceRaised
        border.width: 1
        border.color: win.toastLevel === "error"
                      ? studio.palette.ragRed
                      : (win.toastLevel === "warn"
                         ? studio.palette.ragAmber
                         : (win.toastLevel === "ok" ? studio.palette.ragGreen : studio.palette.accent))
        z: 99

        RowLayout {
            id: toastRow
            anchors.fill: parent
            anchors.leftMargin: 12; anchors.rightMargin: 12
            spacing: 8
            Rectangle {
                width: 7; height: 7; radius: 3.5
                color: parent.parent.border.color
            }
            Text {
                id: toastTxt
                Layout.fillWidth: true
                text: win.toastMessage
                color: studio.palette.text
                font.family: studio.sansFont
                font.pixelSize: 11
                wrapMode: Text.WordWrap
            }
        }
    }
}
