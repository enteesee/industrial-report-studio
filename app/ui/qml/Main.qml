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
    property string activeWorkspaceView: "studio" // "studio" | "chat" | "log"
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

    // Hộp thoại hệ thống chọn file & thư mục (bộ lọc đa dạng dùng chung + hỗ trợ ZIP)
    FileDialog {
        id: addFilesDialog
        title: "Chọn tệp tham chiếu hoặc gói .zip (Office, PDF, Code, Ảnh, ZIP)"
        fileMode: FileDialog.OpenFiles
        nameFilters: studio.referenceFileFilters
        onAccepted: studio.addReferenceFiles(selectedFiles)
    }

    FileDialog {
        id: openPptxDialog
        title: "Chọn tệp PowerPoint (.pptx) gốc hoặc gói .zip chứa 1 PPTX"
        fileMode: FileDialog.OpenFile
        nameFilters: studio.pptxOrZipFileFilters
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
                    visible: win.width >= 960 && win.activeWorkspaceView === "studio"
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

                // Lối tắt Chat AI & Nhật ký AI trên Top Bar
                StudioButton {
                    objectName: "topChatAiBtn"
                    text: "Chat AI"
                    iconName: "chat"
                    variant: win.activeWorkspaceView === "chat" ? "accentSoft" : "secondary"
                    active: win.activeWorkspaceView === "chat"
                    implicitHeight: 28
                    iconSize: 12
                    fontSize: 11
                    horizontalPadding: 9
                    onClicked: win.activeWorkspaceView = (win.activeWorkspaceView === "chat" ? "studio" : "chat")
                }

                StudioButton {
                    objectName: "topAiLogBtn"
                    text: studio.isAnyAiRunning ? "Nhật ký AI ●" : ("Nhật ký (" + studio.aiLogTotalCount + ")")
                    iconName: "history"
                    variant: (win.activeWorkspaceView === "log" || studio.isAnyAiRunning) ? "accentSoft" : "secondary"
                    active: win.activeWorkspaceView === "log"
                    implicitHeight: 28
                    iconSize: 12
                    fontSize: 11
                    horizontalPadding: 9
                    onClicked: win.activeWorkspaceView = (win.activeWorkspaceView === "log" ? "studio" : "log")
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

            // Cột trái: 4 Chế độ + Chat AI / Nhật ký AI + Nguồn tham chiếu
            LeftDock {
                id: leftDock
                Layout.preferredWidth: win.width >= 1160 ? 246 : (win.width >= 940 ? 216 : 196)
                Layout.fillHeight: true
                activeView: win.activeWorkspaceView
                onRequestAddFiles: addFilesDialog.open()
                onRequestLoadPptx: openPptxDialog.open()
                onRequestExportCsv: exportCsvDialog.open()
                onRequestViewChange: function(viewName) { win.activeWorkspaceView = viewName }
                onRequestOpenSettings: function(sec) {
                    settingsDrawer.activeSection = sec
                    settingsDrawer.open()
                }
            }

            // Cột giữa: Chat AI (khi chọn)
            ChatAiPanel {
                visible: win.activeWorkspaceView === "chat"
                Layout.fillWidth: true
                Layout.fillHeight: true
                onRequestOpenApiSettings: {
                    settingsDrawer.activeSection = 2
                    settingsDrawer.open()
                }
            }

            // Cột giữa: Nhật ký AI (khi chọn)
            AiLogPanel {
                visible: win.activeWorkspaceView === "log"
                Layout.fillWidth: true
                Layout.fillHeight: true
                onRequestClose: win.activeWorkspaceView = "studio"
            }

            // Cột giữa: Thanh chế độ riêng + Sân khấu Slide + Prompt Bar + Filmstrip
            ColumnLayout {
                visible: win.activeWorkspaceView === "studio"
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: win.isCompactWindow ? 12 : 18
                Layout.rightMargin: win.isCompactWindow ? 12 : 18
                Layout.topMargin: win.isCompactWindow ? 8 : 12
                Layout.bottomMargin: win.isCompactWindow ? 8 : 10
                spacing: win.isCompactWindow ? 7 : 9

                // Tiêu đề slide + Nút phụ theo chế độ + Nút Chạy AI nhãn riêng theo chế độ
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        Text {
                            Layout.fillWidth: true
                            text: studio.selectedSlide.title || studio.currentProjectName
                            color: studio.palette.text
                            font.family: studio.sansFont
                            font.pixelSize: win.isCompactWindow ? 14 : 15
                            font.weight: Font.DemiBold
                            font.letterSpacing: -0.25
                            elide: Text.ElideRight
                        }

                        RowLayout {
                            spacing: 6
                            StudioChip {
                                text: studio.modeMeta.badge || "MODE"
                                monospace: true
                                tone: "accent"
                                implicitHeight: 19
                            }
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
                        visible: !studio.isRunning && studio.reportMode === "create_from_files" && win.width >= 960
                        text: "Lập dàn ý"
                        iconName: "file"
                        variant: "secondary"
                        implicitHeight: win.isCompactWindow ? 30 : 34
                        fontSize: 11
                        onClicked: studio.startPipeline(true, false)
                    }

                    StudioButton {
                        visible: win.width >= 1040 && !studio.isRunning && studio.reportMode !== "edit_pptx" && studio.reportMode !== "translate_pptx"
                        text: "Khung mẫu"
                        iconName: "grid"
                        variant: "secondary"
                        implicitHeight: win.isCompactWindow ? 30 : 34
                        fontSize: 11
                        onClicked: studio.generateDemoPlan()
                    }

                    StudioButton {
                        text: studio.isRunning ? "Dừng" : (studio.modeMeta.run_label || "Chạy AI")
                        iconName: studio.isRunning ? "stop" : "play"
                        variant: studio.isRunning ? "danger" : "primary"
                        implicitHeight: win.isCompactWindow ? 30 : 34
                        fontSize: 12
                        horizontalPadding: win.isCompactWindow ? 12 : 15
                        onClicked: {
                            if (studio.isRunning) studio.stopPipeline()
                            else studio.runWithPrompt(freePromptInput.text)
                        }
                    }
                }

                // ==================== DẢI ĐIỀU KHIỂN RIÊNG BIỆT CHO 4 CHẾ ĐỘ ====================
                Rectangle {
                    id: modeContextStrip
                    Layout.fillWidth: true
                    implicitHeight: modeStripCol.implicitHeight + 16
                    radius: DesignTokens.rMd
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.modeValidation.valid ? studio.palette.border : studio.palette.ragAmber

                    ColumnLayout {
                        id: modeStripCol
                        anchors.left: parent.left; anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 8
                        spacing: 7

                        // ---------- CHẾ ĐỘ 1: SỬA SLIDE (edit_pptx) ----------
                        ColumnLayout {
                            visible: studio.reportMode === "edit_pptx"
                            Layout.fillWidth: true
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 7

                                StudioChip {
                                    property var _srcPptx: studio.currentProject.source_pptx || ({})
                                    property string _rawPptx: String(_srcPptx.original_filename || studio.modeValidation.pptx_name || "deck.pptx")
                                    property string _shortPptx: _rawPptx.length > 28 ? (_rawPptx.slice(0, 26) + "…") : _rawPptx
                                    text: studio.modeValidation.has_pptx
                                          ? ("PPTX gốc: " + _shortPptx + (_srcPptx.from_zip ? " · ZIP" : ""))
                                          : "Thiếu PPTX / ZIP gốc"
                                    tone: studio.modeValidation.has_pptx ? "green" : "amber"
                                    implicitHeight: 24
                                }

                                StudioButton {
                                    text: studio.modeValidation.has_pptx ? "Đổi PPTX / ZIP" : "Mở PPTX / ZIP gốc"
                                    iconName: "slide"
                                    variant: studio.modeValidation.has_pptx ? "secondary" : "accentSoft"
                                    implicitHeight: 26; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                    onClicked: openPptxDialog.open()
                                }

                                StudioChip {
                                    visible: !win.isCompactWindow
                                    text: {
                                        var p = (studio.currentProject.report_meta && studio.currentProject.report_meta.ai_permission) || "layout"
                                        if (p === "text_only") return "Quyền: Chỉ sửa chữ"
                                        if (p === "content") return "Quyền: Nội dung & Số liệu"
                                        if (p === "redesign" || p === "full") return "Quyền: Thiết kế lại"
                                        return "Quyền: Nội dung + Bố cục"
                                    }
                                    tone: "neutral"
                                    implicitHeight: 24
                                }

                                Item { Layout.fillWidth: true }

                                StudioButton {
                                    visible: studio.liveDiff.length > 0
                                    text: "Diff Accept/Reject (" + studio.liveDiff.length + ")"
                                    iconName: "diff"
                                    variant: "accentSoft"
                                    implicitHeight: 26; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                    onClicked: { settingsDrawer.activeSection = 3; settingsDrawer.open() }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6

                                Text {
                                    text: "Slide đích:"
                                    color: studio.palette.textSecondary
                                    font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                                }

                                StudioButton {
                                    text: "Slide " + (studio.selectedSlideIndex + 1)
                                    variant: "secondary"
                                    implicitHeight: 24; fontSize: 10; horizontalPadding: 8
                                    onClicked: studio.selectOnlyCurrentSlideForEdit()
                                }
                                StudioButton {
                                    text: "Tất cả"
                                    variant: "secondary"
                                    implicitHeight: 24; fontSize: 10; horizontalPadding: 8
                                    onClicked: studio.selectAllSlidesForEdit()
                                }

                                Row {
                                    spacing: 4
                                    Repeater {
                                        model: Math.min(8, studio.slidesList.length)
                                        StudioChip {
                                            property var selArr: (studio.currentProject.report_meta && studio.currentProject.report_meta.selected_slide_indices) || []
                                            property bool picked: selArr.indexOf(index) >= 0
                                            text: String(index + 1)
                                            monospace: true
                                            clickable: true
                                            active: picked
                                            implicitHeight: 22
                                            onClicked: studio.toggleSlideEditSelection(index)
                                        }
                                    }
                                }

                                Item { Layout.fillWidth: true }

                                StudioTextField {
                                    visible: !win.isCompactWindow
                                    Layout.preferredWidth: 128
                                    implicitHeight: 26
                                    monospace: true; fontSize: 10
                                    text: (studio.currentProject.report_meta && studio.currentProject.report_meta.slide_scope_expr) || ""
                                    placeholderText: "VD: 1,3-5 | all"
                                    onEditingFinished: studio.updateReportMetaField("slide_scope_expr", text)
                                }
                            }
                        }

                        // ---------- CHẾ ĐỘ 2: TẠO TỪ FILE (create_from_files) ----------
                        ColumnLayout {
                            visible: studio.reportMode === "create_from_files"
                            Layout.fillWidth: true
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 7

                                StudioChip {
                                    text: studio.modeValidation.factual_sources_count > 0
                                          ? (studio.modeValidation.factual_sources_count + " nguồn dữ kiện sẵn sàng")
                                          : "Bắt buộc nạp ≥ 1 nguồn dữ kiện"
                                    tone: studio.modeValidation.factual_sources_count > 0 ? "green" : "amber"
                                    implicitHeight: 24
                                }

                                StudioChip {
                                    visible: {
                                        for (var i = 0; i < studio.referencesList.length; i++)
                                            if (studio.referencesList[i].from_zip) return true
                                        return false
                                    }
                                    text: {
                                        for (var i = 0; i < studio.referencesList.length; i++) {
                                            if (studio.referencesList[i].from_zip && studio.referencesList[i].archive_name)
                                                return "Đọc trong RAM · " + studio.referencesList[i].archive_name
                                        }
                                        return "Đọc từ ZIP trong RAM"
                                    }
                                    tone: "accent"
                                    implicitHeight: 24
                                }

                                StudioChip {
                                    visible: !win.isCompactWindow
                                    text: "Outline từ dữ kiện · Trích dẫn [Nguồn: tên]"
                                    tone: "neutral"
                                    implicitHeight: 24
                                }

                                Item { Layout.fillWidth: true }

                                StudioButton {
                                    text: "+ Nạp file / ZIP"
                                    iconName: "import"
                                    variant: studio.modeValidation.factual_sources_count === 0 ? "accentSoft" : "secondary"
                                    implicitHeight: 26; fontSize: 11; iconSize: 12; horizontalPadding: 10
                                    onClicked: addFilesDialog.open()
                                }
                            }

                            Flow {
                                visible: studio.referencesList.length > 0
                                Layout.fillWidth: true
                                spacing: 5
                                Repeater {
                                    model: studio.referencesList.slice(0, 6)
                                    StudioChip {
                                        property string _fn: String(modelData.original_filename || modelData.name || "Nguồn")
                                        property string _shortFn: _fn.length > 22 ? (_fn.slice(0, 20) + "…") : _fn
                                        text: _shortFn
                                              + " · " + studio.getModeRoleLabelForMode(modelData.role || "primary", studio.reportMode)
                                              + (modelData.from_zip ? " · ZIP" : "")
                                        tone: modelData.enabled !== false ? (modelData.role === "style_reference" ? "amber" : "accent") : "neutral"
                                        implicitHeight: 22
                                    }
                                }
                            }

                            Text {
                                visible: studio.referencesList.length === 0
                                Layout.fillWidth: true
                                text: "Nạp Excel (.xlsx/.xls), CSV, Word, PDF, PPTX, code hoặc nén vào .zip (kéo thả trực tiếp vào cửa sổ). Đọc tại chỗ / trong RAM — không copy tệp gốc vào thư mục app."
                                color: studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11
                                wrapMode: Text.Wrap
                            }
                        }

                        // ---------- CHẾ ĐỘ 3: TẠO TỪ MÔ TẢ (create_from_text) ----------
                        ColumnLayout {
                            visible: studio.reportMode === "create_from_text"
                            Layout.fillWidth: true
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 7

                                StudioChip {
                                    text: "Không bắt buộc file"
                                    tone: "green"
                                    implicitHeight: 22
                                }
                                StudioChip {
                                    text: "Số ước tính gắn thẻ [GIẢ ĐỊNH]"
                                    tone: "amber"
                                    implicitHeight: 22
                                }
                                Text {
                                    visible: !win.isCompactWindow
                                    Layout.fillWidth: true
                                    text: studio.modeValidation.enabled_sources_count > 0
                                          ? ("Có " + studio.modeValidation.enabled_sources_count + " file tham chiếu bổ sung (tùy chọn)")
                                          : "File bên cột trái chỉ là tham chiếu bổ sung tùy chọn"
                                    color: studio.palette.textMuted
                                    font.family: studio.sansFont; font.pixelSize: 10
                                    elide: Text.ElideRight
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6

                                StudioTextField {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 160
                                    implicitHeight: 30
                                    fontSize: 11
                                    text: (studio.currentProject.report_meta && studio.currentProject.report_meta.objective) || ""
                                    placeholderText: "Mục tiêu / Chủ đề báo cáo (bắt buộc)..."
                                    onEditingFinished: studio.updateReportMetaField("objective", text)
                                }

                                StudioTextField {
                                    visible: !win.isCompactWindow
                                    Layout.preferredWidth: 155
                                    implicitHeight: 30
                                    fontSize: 11
                                    text: (studio.currentProject.report_meta && studio.currentProject.report_meta.audience) || ""
                                    placeholderText: "Đối tượng đọc..."
                                    onEditingFinished: studio.updateReportMetaField("audience", text)
                                }

                                StudioDropdown {
                                    Layout.preferredWidth: 92
                                    compact: true
                                    model: [
                                        { v: 6, label: "6 slide" },
                                        { v: 8, label: "8 slide" },
                                        { v: 10, label: "10 slide" },
                                        { v: 12, label: "12 slide" },
                                        { v: 16, label: "16 slide" }
                                    ]
                                    textRole: "label"
                                    currentIndex: {
                                        var c = Number((studio.reportSettings && studio.reportSettings.target_slide_count) || 8)
                                        var vals = [6, 8, 10, 12, 16]
                                        var idx = vals.indexOf(c)
                                        return idx >= 0 ? idx : 1
                                    }
                                    onActivated: function(idx) {
                                        var vals = [6, 8, 10, 12, 16]
                                        studio.updateReportMetaField("slide_count", String(vals[idx] || 8))
                                    }
                                }

                                StudioDropdown {
                                    visible: win.width >= 1020
                                    Layout.preferredWidth: 148
                                    compact: true
                                    model: [
                                        { id: "Điều hành / Ngắn gọn", label: "Điều hành" },
                                        { id: "Kỹ thuật chi tiết", label: "Kỹ thuật sâu" },
                                        { id: "Đề xuất đầu tư", label: "Đề xuất đầu tư" },
                                        { id: "Đào tạo / SOP", label: "Đào tạo / SOP" }
                                    ]
                                    textRole: "label"
                                    currentIndex: {
                                        var t = String((studio.currentProject.report_meta && studio.currentProject.report_meta.tone) || "")
                                        var ids = ["Điều hành / Ngắn gọn", "Kỹ thuật chi tiết", "Đề xuất đầu tư", "Đào tạo / SOP"]
                                        var idx = ids.indexOf(t)
                                        return idx >= 0 ? idx : 0
                                    }
                                    onActivated: function(idx) {
                                        var ids = ["Điều hành / Ngắn gọn", "Kỹ thuật chi tiết", "Đề xuất đầu tư", "Đào tạo / SOP"]
                                        studio.updateReportMetaField("tone", ids[idx] || "Điều hành / Ngắn gọn")
                                    }
                                }
                            }
                        }

                        // ---------- CHẾ ĐỘ 4: DỊCH TÀI LIỆU (translate_pptx) ----------
                        ColumnLayout {
                            visible: studio.reportMode === "translate_pptx"
                            Layout.fillWidth: true
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 7

                                StudioChip {
                                    property var _srcTrPptx: studio.currentProject.source_pptx || ({})
                                    property string _rawTrPptx: String(_srcTrPptx.original_filename || studio.modeValidation.pptx_name || "deck.pptx")
                                    property string _shortTrPptx: _rawTrPptx.length > 28 ? (_rawTrPptx.slice(0, 26) + "…") : _rawTrPptx
                                    text: studio.modeValidation.has_pptx
                                          ? ("PPTX gốc: " + _shortTrPptx + (_srcTrPptx.from_zip ? " · ZIP" : ""))
                                          : "Thiếu PPTX / ZIP gốc để dịch"
                                    tone: studio.modeValidation.has_pptx ? "green" : "amber"
                                    implicitHeight: 24
                                }

                                StudioButton {
                                    text: studio.modeValidation.has_pptx ? "Đổi PPTX / ZIP" : "Mở PPTX / ZIP gốc"
                                    iconName: "slide"
                                    variant: studio.modeValidation.has_pptx ? "secondary" : "accentSoft"
                                    implicitHeight: 26; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                    onClicked: openPptxDialog.open()
                                }

                                Item { Layout.fillWidth: true }

                                StudioChip {
                                    visible: !win.isCompactWindow
                                    text: "Giữ layout · số liệu · mã thiết bị"
                                    tone: "neutral"
                                    implicitHeight: 22
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6

                                Text { text: "Nguồn:"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11 }
                                StudioDropdown {
                                    Layout.preferredWidth: 126
                                    compact: true
                                    model: [
                                        { code: "auto", name: "Tự nhận diện" },
                                        { code: "vi", name: "Tiếng Việt" },
                                        { code: "en", name: "English" },
                                        { code: "ja", name: "日本語" },
                                        { code: "zh", name: "中文" },
                                        { code: "ko", name: "한국어" }
                                    ]
                                    textRole: "name"
                                    currentIndex: {
                                        var s = String((studio.currentProject.report_meta && studio.currentProject.report_meta.translate_source_lang) || "auto")
                                        var codes = ["auto", "vi", "en", "ja", "zh", "ko"]
                                        var idx = codes.indexOf(s)
                                        return idx >= 0 ? idx : 0
                                    }
                                    onActivated: function(idx) {
                                        var codes = ["auto", "vi", "en", "ja", "zh", "ko"]
                                        var tgt = String((studio.currentProject.report_meta && studio.currentProject.report_meta.translate_target_lang) || "en")
                                        studio.setTranslateLanguages(codes[idx] || "auto", tgt)
                                    }
                                }

                                Text { text: "→ Đích:"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11 }
                                StudioDropdown {
                                    Layout.preferredWidth: 142
                                    compact: true
                                    model: studio.supportedLanguages
                                    textRole: "name"
                                    subtitleRole: "code"
                                    currentIndex: {
                                        var tgt = String((studio.currentProject.report_meta && studio.currentProject.report_meta.translate_target_lang) || "en")
                                        for (var i = 0; i < studio.supportedLanguages.length; i++)
                                            if (studio.supportedLanguages[i].code === tgt) return i
                                        return 1
                                    }
                                    onActivated: function(idx) {
                                        if (idx >= 0 && idx < studio.supportedLanguages.length) {
                                            var src = String((studio.currentProject.report_meta && studio.currentProject.report_meta.translate_source_lang) || "auto")
                                            studio.setTranslateLanguages(src, studio.supportedLanguages[idx].code)
                                        }
                                    }
                                }

                                Item { Layout.fillWidth: true }

                                StudioButton {
                                    property int gCnt: studio.currentProject.glossary ? Object.keys(studio.currentProject.glossary).length : 0
                                    property int dCnt: studio.currentProject.do_not_translate ? studio.currentProject.do_not_translate.length : 0
                                    text: "Glossary (" + gCnt + ") · Không dịch (" + dCnt + ")"
                                    iconName: "translate"
                                    variant: "secondary"
                                    implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                    onClicked: { settingsDrawer.activeSection = 3; settingsDrawer.open() }
                                }
                            }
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
                                    placeholderText: studio.modeMeta.prompt_placeholder || "Prompt tự do (không bắt buộc)..."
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
                            text: studio.isAnyAiRunning ? "LIVE ●" : "LIVE"
                            color: studio.palette.accentFg
                            font.family: studio.monoFont
                            font.pixelSize: 9
                            font.weight: Font.Bold
                            font.letterSpacing: 0.6
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: win.activeWorkspaceView = "log"
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: (studio.isAnyAiRunning ? (studio.activeAiFeatureLabel + ": " + studio.activeAiStepLabel) : studio.statusMessage)
                              + (studio.referencesList.length > 0 ? "  ·  " + studio.referencesList.length + " nguồn" : "")
                              + (studio.qaReport && studio.qaReport.score !== undefined ? ("  ·  QC " + studio.qaReport.score + "/100") : "")
                        color: studio.isAnyAiRunning ? studio.palette.accentFg : studio.palette.textMuted
                        font.family: studio.sansFont
                        font.pixelSize: 11
                        elide: Text.ElideRight
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: win.activeWorkspaceView = "log"
                        }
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

    // Vùng kéo thả đa định dạng toàn cửa sổ (Office, PDF, Code, Ảnh, ZIP)
    DropArea {
        id: globalDropArea
        anchors.fill: parent
        z: 95
        onEntered: function(drag) {
            if (drag.hasUrls) drag.accept(Qt.CopyAction)
        }
        onDropped: function(drop) {
            if (drop.hasUrls && drop.urls.length > 0) {
                var list = []
                for (var i = 0; i < drop.urls.length; i++) list.push(String(drop.urls[i]))
                studio.handleDroppedUrls(list)
                drop.acceptProposedAction()
            }
        }
    }

    Rectangle {
        visible: globalDropArea.containsDrag
        anchors.fill: parent
        z: 96
        color: DesignTokens.withAlpha(studio.palette.bg, 0.84)

        Rectangle {
            anchors.centerIn: parent
            width: Math.min(480, parent.width - 48)
            height: 156
            radius: DesignTokens.rXl
            color: studio.palette.surfaceRaised
            border.width: 2
            border.color: studio.palette.accent

            ColumnLayout {
                anchors.centerIn: parent
                spacing: 8
                IconGlyph {
                    Layout.alignment: Qt.AlignHCenter
                    name: "upload"; width: 28; height: 28
                    strokeColor: studio.palette.accentFg
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "Thả tệp hoặc gói .zip vào đây để nạp"
                    color: studio.palette.text
                    font.family: studio.sansFont; font.pixelSize: 15; font.weight: Font.DemiBold
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "PPTX, XLSX, XLS, CSV, DOCX, PDF, Code, Ảnh, ZIP (đọc trực tiếp trong RAM)"
                    color: studio.palette.textSecondary
                    font.family: studio.sansFont; font.pixelSize: 11
                }
            }
        }
    }

    // Toast tinh tế căn giữa phía trên (không che nút Xuất báo cáo / Prompt / Filmstrip)
    Rectangle {
        visible: win.toastMessage.length > 0
        anchors.top: parent.top; anchors.horizontalCenter: parent.horizontalCenter
        anchors.topMargin: 54
        width: Math.min(460, Math.min(parent.width - 48, toastTxt.implicitWidth + 44))
        height: Math.max(34, toastTxt.implicitHeight + 14)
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
