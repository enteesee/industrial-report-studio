import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Window

// Industrial Report Studio — Desktop UI 2026 (gọn chữ, ưu tiên thao tác, hướng dẫn trong tooltip/trợ giúp ?)
ApplicationWindow {
    id: win
    visible: true
    width: 1360
    height: 820
    minimumWidth: 740
    minimumHeight: 540
    title: "Industrial Report Studio — " + studio.currentProjectName
    color: studio.palette.bg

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

    function shortRunLabel(modeId) {
        if (modeId === "edit_pptx") return "Sửa slide"
        if (modeId === "create_from_files") return "Tạo từ file"
        if (modeId === "translate_pptx") return "Dịch PPTX"
        if (modeId === "create_video") return "Tạo video"
        return "Tạo slide"
    }

    function shortPromptPlaceholder(modeId) {
        if (modeId === "edit_pptx") return "Yêu cầu sửa slide..."
        if (modeId === "create_from_files") return "Yêu cầu bổ sung..."
        if (modeId === "translate_pptx") return "Ghi chú dịch..."
        if (modeId === "create_video") return "Mô tả video kỹ thuật 30 giây..."
        return "Mô tả ý tưởng báo cáo..."
    }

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
    Shortcut { sequence: "Ctrl+Return"; onActivated: if (!studio.isRunning && !studio.isStopping) studio.runWithPrompt(freePromptInput.text) }
    Shortcut { sequence: "Ctrl+Z"; onActivated: studio.undo() }
    Shortcut { sequence: "Ctrl+Y"; onActivated: studio.redo() }

    SettingsDrawer { id: settingsDrawer }

    FileDialog {
        id: addFilesDialog
        title: "Chọn tệp tham chiếu hoặc gói .zip"
        fileMode: FileDialog.OpenFiles
        nameFilters: studio.referenceFileFilters
        onAccepted: studio.addReferenceFiles(selectedFiles)
    }

    FileDialog {
        id: openPptxDialog
        title: "Chọn tệp PowerPoint (.pptx) hoặc gói .zip"
        fileMode: FileDialog.OpenFile
        nameFilters: studio.pptxOrZipFileFilters
        onAccepted: studio.loadExistingPptx(selectedFile)
    }

    FileDialog {
        id: inspectImageDialog
        title: "Chọn ảnh kiểm tra lỗi (sàng lọc local)"
        fileMode: FileDialog.OpenFile
        nameFilters: ["Ảnh (*.png *.jpg *.jpeg *.bmp *.webp)"]
        onAccepted: studio.inspectImageFile(selectedFile)
    }

    FolderDialog {
        id: exportFolderDialog
        title: "Chọn thư mục xuất (" + String(studio.reportSettings.export_format || "zip").toUpperCase() + ")"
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

        // ==================== TOP BAR GỌN TINH ====================
        Rectangle {
            Layout.fillWidth: true
            height: win.isCompactWindow ? 44 : 46
            color: studio.palette.surface

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 14
                anchors.rightMargin: 14
                spacing: 7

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

                Rectangle {
                    visible: win.width >= 820
                    width: 1; height: 16
                    color: studio.palette.border
                    Layout.leftMargin: 2; Layout.rightMargin: 2
                }

                StudioDropdown {
                    visible: win.width >= 820
                    Layout.preferredWidth: Math.min(240, Math.max(150, win.width * 0.20))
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

                StudioButton {
                    visible: win.width >= 960 && win.activeWorkspaceView === "studio"
                    text: win.showEditorPanel ? "Ẩn sửa" : "Sửa"
                    iconName: "edit"
                    variant: win.showEditorPanel ? "accentSoft" : "secondary"
                    active: win.showEditorPanel
                    implicitHeight: 28
                    iconSize: 12
                    fontSize: 11
                    horizontalPadding: 9
                    tooltipText: "Mở / ẩn trình sửa slide"
                    onClicked: win.showEditorPanel = !win.showEditorPanel
                }

                StudioButton {
                    objectName: "topChatAiBtn"
                    text: "Chat"
                    iconName: "chat"
                    variant: win.activeWorkspaceView === "chat" ? "accentSoft" : "secondary"
                    active: win.activeWorkspaceView === "chat"
                    implicitHeight: 28
                    iconSize: 12
                    fontSize: 11
                    horizontalPadding: 9
                    tooltipText: "Chat AI — Kiểm thử API"
                    onClicked: win.activeWorkspaceView = (win.activeWorkspaceView === "chat" ? "studio" : "chat")
                }

                StudioButton {
                    objectName: "topAiLogBtn"
                    text: studio.isAnyAiRunning ? "Nhật ký ●" : ("Nhật ký" + (studio.aiLogTotalCount > 0 ? (" " + studio.aiLogTotalCount) : ""))
                    iconName: "history"
                    variant: (win.activeWorkspaceView === "log" || studio.isAnyAiRunning) ? "accentSoft" : "secondary"
                    active: win.activeWorkspaceView === "log"
                    implicitHeight: 28
                    iconSize: 12
                    fontSize: 11
                    horizontalPadding: 9
                    tooltipText: "Nhật ký hoạt động AI"
                    onClicked: win.activeWorkspaceView = (win.activeWorkspaceView === "log" ? "studio" : "log")
                }

                Rectangle {
                    height: 26
                    radius: DesignTokens.rSm
                    implicitWidth: modelRow.implicitWidth + 14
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
                        id: modelPillMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: { settingsDrawer.activeSection = 2; settingsDrawer.open() }
                    }
                    ToolTip.visible: modelPillMa.containsMouse
                    ToolTip.delay: 350
                    ToolTip.text: "Cấu hình API & Model"
                }

                StudioButton {
                    iconName: "settings"
                    variant: "ghost"
                    implicitHeight: 28; implicitWidth: 28; iconSize: 15
                    tooltipText: "Cài đặt"
                    onClicked: { settingsDrawer.activeSection = 0; settingsDrawer.open() }
                }

                StudioButton {
                    iconName: studio.uiTheme === "dark" ? "sun" : "moon"
                    variant: "ghost"
                    implicitHeight: 28; implicitWidth: 28; iconSize: 15
                    tooltipText: studio.uiTheme === "dark" ? "Chuyển Sáng" : "Chuyển Tối"
                    onClicked: studio.toggleUiTheme()
                }

                StudioButton {
                    visible: win.width < 960
                    iconName: "panel"
                    variant: win.showRightInspector ? "accentSoft" : "ghost"
                    implicitHeight: 28; implicitWidth: 28; iconSize: 15
                    tooltipText: "Ẩn / hiện cột cấu hình"
                    onClicked: win.showRightInspector = !win.showRightInspector
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }

        // ==================== KHÔNG GIAN LÀM VIỆC 3 CỘT ====================
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            LeftDock {
                id: leftDock
                Layout.preferredWidth: win.width >= 1160 ? 228 : (win.width >= 940 ? 204 : 188)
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

            ChatAiPanel {
                visible: win.activeWorkspaceView === "chat"
                Layout.fillWidth: true
                Layout.fillHeight: true
                onRequestOpenApiSettings: {
                    settingsDrawer.activeSection = 2
                    settingsDrawer.open()
                }
            }

            AiLogPanel {
                visible: win.activeWorkspaceView === "log"
                Layout.fillWidth: true
                Layout.fillHeight: true
                onRequestClose: win.activeWorkspaceView = "studio"
            }

            // Cột giữa: Header + Thanh điều khiển 1 dòng + Sân khấu Slide + Prompt + Filmstrip
            ColumnLayout {
                visible: win.activeWorkspaceView === "studio"
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: win.isCompactWindow ? 12 : 16
                Layout.rightMargin: win.isCompactWindow ? 12 : 16
                Layout.topMargin: win.isCompactWindow ? 8 : 10
                Layout.bottomMargin: win.isCompactWindow ? 8 : 10
                spacing: win.isCompactWindow ? 6 : 8

                // Tiêu đề slide tối giản + nút hành động chính
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1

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
                            Text {
                                text: (studio.selectedSlideIndex + 1) + " / " + Math.max(1, studio.slideCount)
                                color: studio.palette.textSecondary
                                font.family: studio.monoFont
                                font.pixelSize: 11
                                font.weight: Font.Medium
                            }
                            Text { text: "·"; color: studio.palette.textMuted; font.pixelSize: 11 }
                            Text {
                                text: String(studio.selectedSlide.layout || "agenda").toUpperCase()
                                color: studio.palette.textMuted
                                font.family: studio.monoFont
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                            }
                            Text {
                                visible: studio.isRunning
                                text: "· " + studio.currentStep
                                color: studio.palette.accentFg
                                font.family: studio.sansFont
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                        }
                    }

                    StudioButton {
                        visible: !studio.isRunning && !studio.isStopping && studio.reportMode === "create_from_files" && win.width >= 960
                        text: "Dàn ý"
                        iconName: "file"
                        variant: "secondary"
                        implicitHeight: win.isCompactWindow ? 30 : 32
                        fontSize: 11
                        horizontalPadding: 10
                        tooltipText: "Lập dàn ý từ dữ kiện trước khi tạo slide"
                        onClicked: studio.startPipeline(true, false)
                    }

                    StudioButton {
                        visible: win.width >= 1040 && !studio.isRunning && !studio.isStopping && studio.reportMode !== "edit_pptx" && studio.reportMode !== "translate_pptx"
                        text: "Mẫu"
                        iconName: "grid"
                        variant: "secondary"
                        implicitHeight: win.isCompactWindow ? 30 : 32
                        fontSize: 11
                        horizontalPadding: 10
                        tooltipText: "Dựng khung mẫu offline (0 token)"
                        onClicked: studio.generateDemoPlan()
                    }

                    StudioButton {
                        objectName: "runPipelineBtn"
                        text: studio.isRunning ? "Đang chạy…" : win.shortRunLabel(studio.reportMode)
                        iconName: "play"
                        variant: "primary"
                        enabled: !studio.isRunning && !studio.isStopping
                        implicitHeight: win.isCompactWindow ? 30 : 32
                        fontSize: 12
                        horizontalPadding: win.isCompactWindow ? 12 : 14
                        tooltipText: studio.isRunning ? "Đang chạy tiến trình AI" : (studio.modeMeta.run_label || "Chạy AI")
                        onClicked: studio.runWithPrompt(freePromptInput.text)
                    }

                    StudioButton {
                        objectName: "stopPipelineBtn"
                        visible: studio.isRunning || studio.isStopping
                        enabled: studio.isRunning && !studio.isStopping
                        text: studio.isStopping ? "Đang dừng…" : "Dừng"
                        iconName: "stop"
                        variant: "danger"
                        implicitHeight: win.isCompactWindow ? 30 : 32
                        fontSize: 12
                        horizontalPadding: win.isCompactWindow ? 11 : 13
                        tooltipText: studio.isStopping ? "Đang hủy request/stream…" : "Dừng ngay tiến trình AI đang chạy"
                        onClicked: studio.stopPipeline()
                    }
                }

                // ==================== DẢI THAO TÁC 1 DÒNG CHO 4 CHẾ ĐỘ (KHÔNG CHỮ GIẢI THÍCH) ====================
                Rectangle {
                    id: modeContextStrip
                    Layout.fillWidth: true
                    implicitHeight: modeStripCol.implicitHeight + 12
                    radius: DesignTokens.rMd
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.modeValidation.valid ? studio.palette.border : studio.palette.ragAmber

                    ColumnLayout {
                        id: modeStripCol
                        anchors.left: parent.left; anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 6
                        spacing: 6

                        // ---------- CHẾ ĐỘ 1: SỬA SLIDE (edit_pptx) ----------
                        RowLayout {
                            visible: studio.reportMode === "edit_pptx"
                            Layout.fillWidth: true
                            spacing: 6

                            StudioButton {
                                property var _srcPptx: studio.currentProject.source_pptx || ({})
                                property string _rawPptx: String(_srcPptx.original_filename || studio.modeValidation.pptx_name || "")
                                property string _shortPptx: _rawPptx.length > 20 ? (_rawPptx.slice(0, 18) + "…") : _rawPptx
                                text: studio.modeValidation.has_pptx ? _shortPptx : "Mở PPTX"
                                iconName: "slide"
                                variant: studio.modeValidation.has_pptx ? "secondary" : "accentSoft"
                                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                tooltipText: studio.modeValidation.has_pptx
                                             ? ("PPTX gốc: " + _rawPptx + " — bấm để đổi")
                                             : "Chọn tệp .pptx hoặc .zip chứa 1 PPTX"
                                onClicked: openPptxDialog.open()
                            }

                            StudioButton {
                                text: "Slide " + (studio.selectedSlideIndex + 1)
                                variant: "secondary"
                                implicitHeight: 26; fontSize: 10; horizontalPadding: 7
                                tooltipText: "Chỉ sửa slide đang xem"
                                onClicked: studio.selectOnlyCurrentSlideForEdit()
                            }

                            StudioButton {
                                text: "Tất cả"
                                variant: "secondary"
                                implicitHeight: 26; fontSize: 10; horizontalPadding: 7
                                tooltipText: "Chọn toàn bộ slide"
                                onClicked: studio.selectAllSlidesForEdit()
                            }

                            Row {
                                spacing: 3
                                Repeater {
                                    model: Math.min(8, studio.slideCount)
                                    StudioChip {
                                        property var selArr: (studio.currentProject.report_meta && studio.currentProject.report_meta.selected_slide_indices) || []
                                        property bool picked: selArr.indexOf(index) >= 0
                                        text: String(index + 1)
                                        monospace: true
                                        clickable: true
                                        active: picked
                                        implicitHeight: 24
                                        onClicked: studio.toggleSlideEditSelection(index)
                                    }
                                }
                            }

                            Item { Layout.fillWidth: true }

                            StudioTextField {
                                visible: !win.isCompactWindow
                                Layout.preferredWidth: 96
                                implicitHeight: 26
                                monospace: true; fontSize: 10
                                text: (studio.currentProject.report_meta && studio.currentProject.report_meta.slide_scope_expr) || ""
                                placeholderText: "1,3-5"
                                onEditingFinished: studio.updateReportMetaField("slide_scope_expr", text)
                            }

                            StudioButton {
                                visible: studio.liveDiff.length > 0
                                text: "Diff (" + studio.liveDiff.length + ")"
                                iconName: "diff"
                                variant: "accentSoft"
                                implicitHeight: 26; fontSize: 11; iconSize: 12; horizontalPadding: 8
                                tooltipText: "Duyệt thay đổi Accept / Reject"
                                onClicked: { settingsDrawer.activeSection = 3; settingsDrawer.open() }
                            }

                            StudioHelpTip {
                                title: "Sửa slide"
                                text: "Chọn PPTX/ZIP gốc, chọn slide đích cần sửa và mức quyền sửa ở cột phải. Sau khi chạy, mở Diff để duyệt từng slide."
                            }
                        }

                        // ---------- CHẾ ĐỘ 2: TẠO TỪ FILE (create_from_files) ----------
                        RowLayout {
                            visible: studio.reportMode === "create_from_files"
                            Layout.fillWidth: true
                            spacing: 7

                            StudioChip {
                                text: studio.modeValidation.factual_sources_count > 0
                                      ? (studio.modeValidation.factual_sources_count + " nguồn")
                                      : "Cần ≥ 1 file"
                                iconName: studio.modeValidation.factual_sources_count > 0 ? "ok" : "file"
                                tone: studio.modeValidation.factual_sources_count > 0 ? "green" : "amber"
                                implicitHeight: 26
                                tooltipText: studio.modeValidation.factual_sources_count > 0
                                             ? "Đã sẵn sàng dựng báo cáo từ dữ kiện và trích dẫn [Nguồn: tên]"
                                             : "Nạp ít nhất 1 tệp dữ kiện (Excel, CSV, Word, PDF, Code hoặc .zip)"
                            }

                            StudioChip {
                                visible: {
                                    for (var i = 0; i < studio.referencesList.length; i++)
                                        if (studio.referencesList[i].from_zip) return true
                                    return false
                                }
                                text: "ZIP · RAM"
                                tone: "accent"
                                monospace: true
                                implicitHeight: 26
                                tooltipText: "Đọc trực tiếp tệp trong ZIP trên RAM, không giải nén ra đĩa"
                            }

                            Item { Layout.fillWidth: true }

                            StudioButton {
                                text: "Nạp file"
                                iconName: "import"
                                variant: studio.modeValidation.factual_sources_count === 0 ? "accentSoft" : "secondary"
                                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 10
                                tooltipText: "Nạp Excel, CSV, Word, PDF, PPTX, Code, Ảnh hoặc .zip"
                                onClicked: addFilesDialog.open()
                            }

                            StudioHelpTip {
                                title: "Tạo từ file"
                                text: "Bắt buộc nạp ≥ 1 nguồn dữ kiện (Excel, CSV, Word, PDF, PPTX, code hoặc .zip). Báo cáo dựng dàn ý bám dữ kiện, trích dẫn [Nguồn: tên] và không copy tệp gốc vào app."
                            }
                        }

                        // ---------- CHẾ ĐỘ 3: TẠO TỪ MÔ TẢ (create_from_text) ----------
                        RowLayout {
                            visible: studio.reportMode === "create_from_text"
                            Layout.fillWidth: true
                            spacing: 6

                            StudioTextField {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 160
                                implicitHeight: 30
                                fontSize: 11
                                text: (studio.currentProject.report_meta && studio.currentProject.report_meta.objective) || ""
                                placeholderText: "Mục tiêu báo cáo..."
                                onEditingFinished: studio.updateReportMetaField("objective", text)
                            }

                            StudioTextField {
                                visible: !win.isCompactWindow
                                Layout.preferredWidth: 168
                                implicitHeight: 30
                                fontSize: 11
                                text: (studio.currentProject.report_meta && studio.currentProject.report_meta.audience) || ""
                                placeholderText: "Đối tượng..."
                                onEditingFinished: studio.updateReportMetaField("audience", text)
                            }

                            StudioDropdown {
                                Layout.preferredWidth: 88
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
                                Layout.preferredWidth: 136
                                compact: true
                                model: [
                                    { id: "Điều hành / Ngắn gọn", label: "Điều hành" },
                                    { id: "Kỹ thuật chi tiết", label: "Kỹ thuật" },
                                    { id: "Đề xuất đầu tư", label: "Đầu tư" },
                                    { id: "Đào tạo / SOP", label: "SOP" }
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

                            StudioHelpTip {
                                title: "Tạo từ mô tả"
                                text: "Không bắt buộc file (file bên cột trái chỉ tham chiếu bổ sung). Số liệu ước tính sẽ gắn thẻ [GIẢ ĐỊNH]."
                            }
                        }

                        // ---------- CHẾ ĐỘ 5: VIDEO KỸ THUẬT 3D (create_video) ----------
                        RowLayout {
                            visible: studio.reportMode === "create_video"
                            Layout.fillWidth: true
                            spacing: 6
                            StudioButton {
                                text: "Game huấn luyện"
                                iconName: "play"
                                variant: "secondary"
                                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                tooltipText: "Xuất game câu hỏi HTML offline từ mô tả + tham chiếu"
                                onClicked: studio.exportTrainingGame(freePromptInput.text)
                            }
                            StudioButton {
                                text: "Kiểm tra lỗi bằng ảnh"
                                iconName: "image"
                                variant: "secondary"
                                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                tooltipText: "Sàng lọc vùng nghi ngờ local, xuất ảnh chú thích (cần người xác nhận)"
                                onClicked: inspectImageDialog.open()
                            }
                            StudioHelpTip {
                                title: "Video kỹ thuật 3D"
                                text: "Mô tả ở ô prompt bên dưới, tham chiếu tùy chọn. AI chỉ viết JSON cảnh (ít token), app render mô phỏng 3D dây chuyền/camera AI Vision/máy móc + dashboard realtime thành MP4 30 giây."
                            }
                        }

                        // ---------- CHẾ ĐỘ 4: DỊCH TÀI LIỆU (translate_pptx) ----------
                        RowLayout {
                            visible: studio.reportMode === "translate_pptx"
                            Layout.fillWidth: true
                            spacing: 6

                            StudioButton {
                                property var _srcTrPptx: studio.currentProject.source_pptx || ({})
                                property string _rawTrPptx: String(_srcTrPptx.original_filename || studio.modeValidation.pptx_name || "")
                                property string _shortTrPptx: _rawTrPptx.length > 20 ? (_rawTrPptx.slice(0, 18) + "…") : _rawTrPptx
                                text: studio.modeValidation.has_pptx ? _shortTrPptx : "Mở PPTX"
                                iconName: "slide"
                                variant: studio.modeValidation.has_pptx ? "secondary" : "accentSoft"
                                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                tooltipText: studio.modeValidation.has_pptx
                                             ? ("PPTX gốc: " + _rawTrPptx + " — bấm để đổi")
                                             : "Chọn tệp .pptx hoặc .zip chứa 1 PPTX để dịch"
                                onClicked: openPptxDialog.open()
                            }

                            StudioDropdown {
                                Layout.preferredWidth: 116
                                compact: true
                                model: [
                                    { code: "auto", name: "Tự động" },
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

                            Text { text: "→"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 12 }

                            StudioDropdown {
                                Layout.preferredWidth: 124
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
                                text: "Glossary (" + (gCnt + dCnt) + ")"
                                iconName: "translate"
                                variant: "secondary"
                                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                tooltipText: "Glossary (" + gCnt + ") · Không dịch (" + dCnt + ")"
                                onClicked: { settingsDrawer.activeSection = 3; settingsDrawer.open() }
                            }

                            StudioHelpTip {
                                title: "Dịch PPTX"
                                text: "Giữ nguyên bố cục, số liệu và mã thiết bị. Cấu hình thuật ngữ cố định trong Glossary."
                            }
                        }
                    }
                }

                // Sân khấu Slide Preview + LIVE VIEW trạng thái thời gian thực
                Rectangle {
                    id: stageContainer
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    // Thấp để ô prompt kéo cao nở LÊN TRÊN (đáy cố định), không tràn xuống dưới
                    Layout.minimumHeight: 110
                    Layout.preferredHeight: 110
                    radius: DesignTokens.rLg
                    color: studio.palette.stageBg
                    border.width: studio.liveStageState === "building" ? 1.5 : 1
                    border.color: studio.liveStageState === "building" ? studio.palette.accent : studio.palette.border

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 0

                        // Dải LIVE VIEW mỏng ở đỉnh sân khấu (chấm mờ khi analysis / chấm LIVE heartbeat khi dựng slide)
                        Rectangle {
                            id: liveViewBar
                            objectName: "liveViewBar"
                            visible: studio.liveStageState !== "idle"
                            Layout.fillWidth: true
                            height: 30
                            radius: DesignTokens.rLg
                            color: studio.liveStageState === "building"
                                   ? studio.palette.accentSoft
                                   : (studio.liveStageState === "error"
                                      ? studio.palette.ragRedSoft
                                      : (studio.liveStageState === "done"
                                         ? studio.palette.ragGreenSoft
                                         : studio.palette.surfaceRaised))

                            Rectangle {
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                height: 10; color: parent.color
                            }
                            Rectangle {
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                height: 1; color: studio.palette.borderSubtle
                            }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 12; anchors.rightMargin: 10
                                spacing: 8

                                // 1. Chấm LIVE heartbeat khi đang dựng/sửa slide
                                Item {
                                    id: liveHeartbeatBadge
                                    objectName: "liveHeartbeatBadge"
                                    visible: studio.liveStageState === "building"
                                    implicitWidth: liveBadgeRow.implicitWidth + 12
                                    height: 20

                                    Rectangle {
                                        anchors.fill: parent
                                        radius: 10
                                        color: DesignTokens.withAlpha(studio.palette.ragRed, 0.16)
                                        border.width: 1
                                        border.color: DesignTokens.withAlpha(studio.palette.ragRed, 0.55)
                                    }

                                    RowLayout {
                                        id: liveBadgeRow
                                        anchors.centerIn: parent
                                        spacing: 5

                                        Item {
                                            width: 12; height: 12
                                            Rectangle {
                                                id: livePulseRing
                                                anchors.centerIn: parent
                                                width: 12; height: 12; radius: 6
                                                color: "transparent"
                                                border.width: 1.5
                                                border.color: studio.palette.ragRed
                                                opacity: 0.45
                                                SequentialAnimation {
                                                    id: heartbeatAnim
                                                    objectName: "liveHeartbeatAnim"
                                                    running: studio.liveStageState === "building" && !DesignTokens.reduceMotion
                                                    loops: Animation.Infinite
                                                    ParallelAnimation {
                                                        NumberAnimation { target: livePulseRing; property: "scale"; from: 0.72; to: 1.38; duration: 240; easing.type: Easing.OutCubic }
                                                        NumberAnimation { target: livePulseRing; property: "opacity"; from: 0.85; to: 0.12; duration: 240 }
                                                    }
                                                    ParallelAnimation {
                                                        NumberAnimation { target: livePulseRing; property: "scale"; from: 1.38; to: 0.78; duration: 180; easing.type: Easing.InOutSine }
                                                        NumberAnimation { target: livePulseRing; property: "opacity"; from: 0.12; to: 0.65; duration: 180 }
                                                    }
                                                    ParallelAnimation {
                                                        NumberAnimation { target: livePulseRing; property: "scale"; from: 0.78; to: 1.24; duration: 220; easing.type: Easing.OutCubic }
                                                        NumberAnimation { target: livePulseRing; property: "opacity"; from: 0.65; to: 0.08; duration: 220 }
                                                    }
                                                    PauseAnimation { duration: 480 }
                                                }
                                            }
                                            Rectangle {
                                                id: liveHeartbeatDot
                                                objectName: "liveHeartbeatDot"
                                                anchors.centerIn: parent
                                                width: 7; height: 7; radius: 3.5
                                                color: studio.palette.ragRed
                                                SequentialAnimation on opacity {
                                                    running: studio.liveStageState === "building" && !DesignTokens.reduceMotion
                                                    loops: Animation.Infinite
                                                    NumberAnimation { from: 1.0; to: 0.45; duration: 260; easing.type: Easing.InOutSine }
                                                    NumberAnimation { from: 0.45; to: 1.0; duration: 200; easing.type: Easing.InOutSine }
                                                    NumberAnimation { from: 1.0; to: 0.6; duration: 200; easing.type: Easing.InOutSine }
                                                    NumberAnimation { from: 0.6; to: 1.0; duration: 460; easing.type: Easing.InOutSine }
                                                }
                                            }
                                        }

                                        Text {
                                            text: "LIVE"
                                            color: studio.palette.ragRed
                                            font.family: studio.monoFont
                                            font.pixelSize: 9
                                            font.weight: Font.Bold
                                            font.letterSpacing: 0.8
                                        }
                                    }
                                }

                                // 2. Chấm mờ tĩnh khi đang ở bước phân tích (chưa có slide)
                                Rectangle {
                                    id: liveDimmedDot
                                    objectName: "liveDimmedDot"
                                    visible: studio.liveStageState === "analysis"
                                    width: 8; height: 8; radius: 4
                                    color: studio.palette.textMuted
                                    opacity: 0.42
                                }

                                // 3. Chấm trạng thái khác (stopping / stopped / done / error)
                                Rectangle {
                                    visible: studio.liveStageState !== "building" && studio.liveStageState !== "analysis"
                                    width: 7; height: 7; radius: 3.5
                                    color: studio.liveStageState === "done"
                                           ? studio.palette.ragGreen
                                           : (studio.liveStageState === "error"
                                              ? studio.palette.ragRed
                                              : (studio.liveStageState === "stopping" ? studio.palette.ragAmber : studio.palette.textMuted))
                                }

                                Text {
                                    objectName: "liveStageText"
                                    Layout.fillWidth: true
                                    text: {
                                        if (studio.liveStageState === "building" && studio.liveSlideSummary.length > 0)
                                            return studio.liveSlideSummary
                                        return studio.liveStepLabel || studio.statusMessage
                                    }
                                    color: studio.liveStageState === "error"
                                           ? studio.palette.ragRed
                                           : (studio.liveStageState === "done" ? studio.palette.ragGreen : studio.palette.text)
                                    font.family: studio.sansFont
                                    font.pixelSize: 11
                                    font.weight: Font.Medium
                                    elide: Text.ElideRight
                                }

                                Repeater {
                                    model: studio.liveStageState === "building" ? studio.liveChangedBlocks : []
                                    StudioChip {
                                        objectName: "liveChangedBlockChip"
                                        text: "✎ " + modelData
                                        tone: "accent"
                                        implicitHeight: 20
                                        tooltipText: "Khối AI vừa thêm/sửa trên slide đang dựng"
                                    }
                                }

                                StudioChip {
                                    objectName: "liveActiveSkillChip"
                                    visible: studio.liveActiveSkill.length > 0 && (studio.liveStageState === "analysis" || studio.liveStageState === "building")
                                    text: studio.liveActiveSkill
                                    tone: studio.liveStageState === "building" ? "accent" : "neutral"
                                    implicitHeight: 20
                                    tooltipText: "Kỹ năng đang áp dụng cho bước/slide này"
                                }
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            SlidePreview {
                                id: mainSlidePreview
                                objectName: "mainSlidePreview"
                                anchors.fill: parent
                                anchors.margins: win.isCompactWindow ? 6 : 10
                                opacity: studio.liveStageState === "analysis" ? 0.36 : 1.0
                                Behavior on opacity { NumberAnimation { duration: DesignTokens.animNormal } }
                                slideData: studio.selectedSlide
                                slideTheme: studio.activeSlideTheme
                                slideIndex: studio.selectedSlideIndex
                                totalSlides: studio.slideCount
                                isProcessing: studio.liveStageState === "building" && studio.selectedSlideIndex === studio.currentProcessingSlide
                                slideSizeKey: studio.reportSettings.slide_size || "16:9"
                                slideAspectRatio: Number(studio.reportSettings.slide_aspect_ratio || 0)
                            }

                            // Lớp phủ bước Analysis (khi chưa dựng slide): chấm mờ + tên bước đang chạy
                            Rectangle {
                                id: liveAnalysisOverlay
                                objectName: "liveAnalysisOverlay"
                                visible: studio.liveStageState === "analysis"
                                anchors.centerIn: parent
                                width: Math.min(430, parent.width - 36)
                                implicitHeight: analysisCol.implicitHeight + 24
                                radius: DesignTokens.rLg
                                color: DesignTokens.withAlpha(studio.palette.surfaceRaised, 0.94)
                                border.width: 1
                                border.color: studio.palette.borderStrong

                                ColumnLayout {
                                    id: analysisCol
                                    anchors.left: parent.left; anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.margins: 14
                                    spacing: 6

                                    RowLayout {
                                        spacing: 8
                                        Rectangle {
                                            width: 9; height: 9; radius: 4.5
                                            color: studio.palette.textMuted
                                            opacity: 0.45
                                        }
                                        Text {
                                            text: "ĐANG PHÂN TÍCH (CHƯA DỰNG SLIDE)"
                                            color: studio.palette.textMuted
                                            font.family: studio.monoFont
                                            font.pixelSize: 10
                                            font.weight: Font.Bold
                                            font.letterSpacing: 0.6
                                        }
                                    }

                                    Text {
                                        Layout.fillWidth: true
                                        text: studio.liveStepLabel || "Đang phân tích yêu cầu…"
                                        color: studio.palette.text
                                        font.family: studio.sansFont
                                        font.pixelSize: 13
                                        font.weight: Font.DemiBold
                                        wrapMode: Text.WordWrap
                                    }

                                    Text {
                                        visible: studio.liveActiveSkill.length > 0
                                        Layout.fillWidth: true
                                        text: "Kỹ năng đang dùng: " + studio.liveActiveSkill
                                        color: studio.palette.accentFg
                                        font.family: studio.sansFont
                                        font.pixelSize: 11
                                        elide: Text.ElideRight
                                    }

                                    Text {
                                        visible: studio.liveStagePreview.length > 0
                                        Layout.fillWidth: true
                                        text: studio.liveStagePreview
                                        color: studio.palette.textSecondary
                                        font.family: studio.monoFont
                                        font.pixelSize: 11
                                        wrapMode: Text.WordWrap
                                    }

                                    ColumnLayout {
                                        visible: studio.liveDraftTitles.length > 0
                                        Layout.fillWidth: true
                                        Layout.topMargin: 4
                                        spacing: 3
                                        Repeater {
                                            model: studio.liveDraftTitles.slice(0, 6)
                                            Text {
                                                Layout.fillWidth: true
                                                text: (index + 1) + ". " + String(modelData)
                                                color: studio.palette.text
                                                font.family: studio.sansFont
                                                font.pixelSize: 11
                                                elide: Text.ElideRight
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Ô PROMPT GỌN — tay kéo ở mép TRÊN: kéo lên = cao hơn, kéo xuống = thấp hơn
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    Item {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 12
                        MouseArea {
                            id: promptDragHandle
                            objectName: "promptDragHandle"
                            anchors.fill: parent
                            cursorShape: Qt.SizeVerCursor
                            hoverEnabled: true
                            property real startGlobalY: 0
                            property int startH: 42
                            property int dragH: -1
                            // Tọa độ toàn cục: mép trên di chuyển theo chiều cao nên
                            // tọa độ cục bộ gây vòng phản hồi, kéo lên không ăn.
                            onPressed: function(mouse) {
                                startGlobalY = mapToItem(null, mouse.x, mouse.y).y
                                startH = studio.promptHeight
                                dragH = startH
                            }
                            onPositionChanged: function(mouse) {
                                if (!pressed) return
                                var globalY = mapToItem(null, mouse.x, mouse.y).y
                                dragH = Math.max(38, Math.min(240, Math.round(startH + (startGlobalY - globalY))))
                            }
                            onReleased: {
                                if (dragH > 0) studio.setPromptHeight(dragH)
                                dragH = -1
                            }
                            onCanceled: dragH = -1
                            Rectangle {
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.verticalCenter: parent.verticalCenter
                                width: 44; height: 4; radius: 2
                                color: promptDragHandle.pressed || promptDragHandle.containsMouse
                                       ? studio.palette.accentFg : studio.palette.borderStrong
                            }
                        }
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.preferredHeight: promptDragHandle.dragH > 0 ? promptDragHandle.dragH
                                                           : Math.max(38, studio.promptHeight)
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
                                anchors.leftMargin: 11
                                anchors.rightMargin: 7
                                anchors.topMargin: 5
                                anchors.bottomMargin: 5
                                spacing: 7

                                IconGlyph {
                                    name: "terminal"
                                    width: 14; height: 14
                                    Layout.alignment: Qt.AlignTop
                                    Layout.topMargin: 4
                                    strokeColor: freePromptInput.activeFocus ? studio.palette.accentFg : studio.palette.textMuted
                                }

                                TextArea {
                                    id: freePromptInput
                                    wrapMode: TextArea.Wrap
                                    Layout.fillHeight: true
                                    objectName: "freePromptInput"
                                    Layout.fillWidth: true
                                    readOnly: studio.isRunning || studio.isStopping
                                    text: studio.userPrompt
                                    placeholderText: win.shortPromptPlaceholder(studio.reportMode)
                                    color: studio.palette.text
                                    placeholderTextColor: studio.palette.textMuted
                                    selectionColor: DesignTokens.withAlpha(studio.palette.accent, 0.3)
                                    font.family: studio.sansFont
                                    font.pixelSize: win.isCompactWindow ? 12 : 13
                                    background: Item {}
                                    onEditingFinished: studio.setUserPrompt(text)
                                    Keys.onPressed: function(event) { if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && (event.modifiers & Qt.ControlModifier)) { if (!studio.isRunning && !studio.isStopping) studio.runWithPrompt(text); event.accepted = true } }
                                }

                                StudioButton {
                                    text: "Mẫu"
                                    Layout.alignment: Qt.AlignBottom
                                    variant: win.showPromptPresets ? "accentSoft" : "ghost"
                                    enabled: !studio.isRunning && !studio.isStopping
                                    implicitHeight: 28
                                    fontSize: 11
                                    horizontalPadding: 8
                                    tooltipText: "Mẫu lệnh nhanh"
                                    onClicked: win.showPromptPresets = !win.showPromptPresets
                                }

                                StudioButton {
                                    objectName: "promptSendBtn"
                                    Layout.alignment: Qt.AlignBottom | Qt.AlignRight
                                    text: studio.isStopping ? "Đang dừng…" : (studio.isRunning ? "Đang chạy" : "Gửi")
                                    iconName: "send"
                                    variant: "accentSoft"
                                    enabled: !studio.isRunning && !studio.isStopping
                                    implicitHeight: 28
                                    iconSize: 12
                                    fontSize: 12
                                    horizontalPadding: 10
                                    tooltipText: studio.isRunning ? "Đang chạy tiến trình AI — bấm Dừng để hủy" : "Chạy với prompt (Ctrl+Enter)"
                                    onClicked: studio.runWithPrompt(freePromptInput.text)
                                }
                            }
                        }
                    }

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

                // Filmstrip đủ toàn bộ slide (bấm từng slide xem ngay) + Thanh trạng thái
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        StudioButton {
                            iconName: "chevron-left"
                            variant: "ghost"
                            implicitWidth: 24; implicitHeight: 32; iconSize: 13
                            enabled: studio.selectedSlideIndex > 0
                            tooltipText: "Slide trước"
                            onClicked: studio.selectSlide(studio.selectedSlideIndex - 1)
                        }

                        ListView {
                            id: slideFilmstrip
                            objectName: "slideFilmstrip"
                            Layout.fillWidth: true
                            height: 36
                            orientation: ListView.Horizontal
                            spacing: 5
                            clip: true
                            model: studio.slidesMetaList

                            onCurrentIndexChanged: positionViewAtIndex(studio.selectedSlideIndex, ListView.Contain)
                            Connections {
                                target: studio
                                function onSelectedSlideChanged() {
                                    if (studio.selectedSlideIndex >= 0 && studio.selectedSlideIndex < slideFilmstrip.count)
                                        slideFilmstrip.positionViewAtIndex(studio.selectedSlideIndex, ListView.Contain)
                                }
                            }

                            delegate: Rectangle {
                                height: 34
                                width: Math.max(76, Math.min(132, thumbRow.implicitWidth + 16))
                                radius: DesignTokens.rSm
                                property bool active: index === studio.selectedSlideIndex
                                property bool buildingNow: studio.liveStageState === "building" && index === studio.currentProcessingSlide
                                property bool pending: !!(modelData && modelData.pending)
                                opacity: pending ? 0.45 : 1.0
                                color: active
                                       ? (navMa.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
                                       : (navMa.pressed ? studio.palette.surfaceActive : (navMa.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceRaised))
                                border.width: (active || buildingNow) ? 1.5 : 1
                                border.color: buildingNow
                                              ? studio.palette.ragRed
                                              : (active ? studio.palette.selectedBorder : studio.palette.border)
                                Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                                RowLayout {
                                    id: thumbRow
                                    anchors.fill: parent
                                    anchors.leftMargin: 7; anchors.rightMargin: 7
                                    spacing: 5

                                    Rectangle {
                                        visible: parent.parent.buildingNow
                                        width: 6; height: 6; radius: 3
                                        color: studio.palette.ragRed
                                    }

                                    Text {
                                        text: String(index + 1).padStart(2, "0")
                                        color: parent.parent.active ? studio.palette.selectedAccent : studio.palette.textMuted
                                        font.family: studio.monoFont
                                        font.pixelSize: 10
                                        font.weight: Font.Bold
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 0
                                        Text {
                                            Layout.fillWidth: true
                                            text: String((modelData && modelData.title) || ("Slide " + (index + 1)))
                                            color: parent.parent.parent.active ? studio.palette.selectedText : studio.palette.textSecondary
                                            font.family: studio.sansFont
                                            font.pixelSize: 10
                                            font.weight: parent.parent.parent.active ? Font.DemiBold : Font.Normal
                                            elide: Text.ElideRight
                                        }
                                        Text {
                                            text: String((modelData && modelData.layout) || "agenda").toUpperCase()
                                            color: studio.palette.textMuted
                                            font.family: studio.monoFont
                                            font.pixelSize: 8
                                        }
                                    }
                                }

                                MouseArea {
                                    id: navMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: studio.selectSlide(index)
                                }
                                ToolTip.visible: navMa.containsMouse
                                ToolTip.delay: 350
                                ToolTip.text: "Slide " + (index + 1) + ": " + String((modelData && modelData.title) || "")
                            }
                        }

                        StudioButton {
                            iconName: "chevron-right"
                            variant: "ghost"
                            implicitWidth: 24; implicitHeight: 32; iconSize: 13
                            enabled: studio.selectedSlideIndex + 1 < studio.slideCount
                            tooltipText: "Slide sau"
                            onClicked: studio.selectSlide(studio.selectedSlideIndex + 1)
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        Rectangle {
                            width: 7; height: 7; radius: 3.5
                            color: studio.isStopping
                                   ? studio.palette.ragAmber
                                   : (studio.isAnyAiRunning
                                      ? studio.palette.accent
                                      : (studio.liveStageState === "error" ? studio.palette.ragRed : studio.palette.ragGreen))
                        }

                        Text {
                            objectName: "bottomStatusText"
                            Layout.fillWidth: true
                            text: studio.isStopping
                                  ? "Đang dừng…"
                                  : (studio.isAnyAiRunning
                                     ? (studio.activeAiFeatureLabel + ": " + studio.activeAiStepLabel)
                                     : studio.statusMessage)
                            color: studio.isAnyAiRunning ? studio.palette.accentFg : studio.palette.textMuted
                            font.family: studio.sansFont
                            font.pixelSize: 11
                            elide: Text.ElideRight
                            MouseArea {
                                id: statusMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: win.activeWorkspaceView = "log"
                            }
                            ToolTip.visible: statusMa.containsMouse
                            ToolTip.delay: 400
                            ToolTip.text: "Mở Nhật ký AI"
                        }

                        Text {
                            text: studio.slideCount + " slide"
                            color: studio.palette.textMuted
                            font.family: studio.monoFont
                            font.pixelSize: 10
                        }
                    }
                }

                SlideEditor {
                    visible: win.showEditorPanel
                    Layout.fillWidth: true
                    Layout.preferredHeight: 210
                }
            }

            RightInspector {
                visible: win.showRightInspector
                Layout.preferredWidth: win.width >= 1180 ? 250 : (win.width >= 960 ? 228 : 210)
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

    DropArea {
        id: globalDropArea
        anchors.fill: parent
        z: 95
        onEntered: function(drag) {
            if (drag.hasUrls) drag.accept(Qt.CopyAction)
        }
        onDropped: function(drop) {
            if (drop.hasUrls && drop.urls.length > 0) {
                // Truyền thẳng QUrl cho bridge chuẩn hóa (String() làm mất thông tin encode)
                studio.handleDroppedUrls(drop.urls)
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
            width: Math.min(380, parent.width - 48)
            height: 124
            radius: DesignTokens.rXl
            color: studio.palette.surfaceRaised
            border.width: 2
            border.color: studio.palette.accent

            ColumnLayout {
                anchors.centerIn: parent
                spacing: 6
                IconGlyph {
                    Layout.alignment: Qt.AlignHCenter
                    name: "upload"; width: 26; height: 26
                    strokeColor: studio.palette.accentFg
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "Thả tệp hoặc .zip"
                    color: studio.palette.text
                    font.family: studio.sansFont; font.pixelSize: 14; font.weight: Font.DemiBold
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "Office · PDF · Code · Ảnh · ZIP"
                    color: studio.palette.textSecondary
                    font.family: studio.sansFont; font.pixelSize: 11
                }
            }
        }
    }

    Rectangle {
        visible: win.toastMessage.length > 0
        anchors.top: parent.top; anchors.horizontalCenter: parent.horizontalCenter
        anchors.topMargin: 52
        width: Math.min(440, Math.min(parent.width - 48, toastTxt.implicitWidth + 44))
        height: Math.max(32, toastTxt.implicitHeight + 14)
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
