import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Window

// Giao diện Desktop v2 gọn, thoáng, ít chữ theo Demo v2 (SPEC 18, 19, 20)
ApplicationWindow {
    id: win
    visible: true
    width: 1360
    height: 820
    minimumWidth: 740
    minimumHeight: 540
    title: "Industrial Report Studio — " + studio.currentProjectName
    color: studio.palette.bg

    property bool showRightInspector: width >= 960
    property bool showEditorPanel: false
    property bool showPromptPresets: false
    property string toastMessage: ""
    property string toastLevel: "info"

    onWidthChanged: {
        if (width >= 1040) showRightInspector = true
    }

    Connections {
        target: studio
        function onToastEmitted(level, message) {
            win.toastLevel = level
            win.toastMessage = message
            toastTimer.restart()
        }
    }

    Timer { id: toastTimer; interval: 4000; onTriggered: win.toastMessage = "" }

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

        // ==================== TOP BAR GỌN SẠCH (DEMO V2) ====================
        Rectangle {
            Layout.fillWidth: true
            height: 46
            color: studio.palette.surface

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16; anchors.rightMargin: 16
                spacing: 10

                // Monogram IR cam an toàn (không icon robot/sparkle)
                Rectangle {
                    width: 24; height: 24; radius: 5
                    color: studio.palette.accent
                    Text {
                        anchors.centerIn: parent; text: "IR"
                        color: "#111418"; font.family: studio.monoFont; font.pixelSize: 11; font.weight: Font.Bold
                    }
                }

                Text {
                    text: "REPORT STUDIO"
                    color: studio.palette.text
                    font.family: studio.sansFont
                    font.pixelSize: 12
                    font.weight: Font.Bold
                    font.letterSpacing: 0.6
                }

                // Tên dự án / chuyển nhanh
                ComboBox {
                    id: prjCombo
                    visible: win.width >= 820
                    Layout.preferredWidth: Math.min(220, win.width * 0.2)
                    implicitHeight: 28
                    model: studio.projectsList
                    textRole: "name"
                    currentIndex: {
                        for (var i = 0; i < studio.projectsList.length; i++)
                            if (studio.projectsList[i].id === studio.currentProjectId) return i
                        return 0
                    }
                    onActivated: function(idx) {
                        if (idx >= 0 && idx < studio.projectsList.length)
                            studio.openProject(studio.projectsList[idx].id)
                    }
                    background: Rectangle { radius: 5; color: "transparent"; border.width: 0 }
                    contentItem: Text {
                        leftPadding: 4; text: prjCombo.displayText
                        color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 12
                        verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight
                    }
                }

                Item { Layout.fillWidth: true }

                // Nút Sửa nhanh (mở SlideEditor thu gọn)
                Button {
                    visible: win.width >= 900
                    implicitHeight: 26; text: win.showEditorPanel ? "Ẩn sửa" : "Sửa slide"
                    background: Rectangle { radius: 5; color: win.showEditorPanel ? studio.palette.accentSoft : "transparent"; border.width: 1; border.color: win.showEditorPanel ? studio.palette.accent : studio.palette.border }
                    contentItem: Text { text: parent.text; color: win.showEditorPanel ? studio.palette.accent : studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; leftPadding: 9; rightPadding: 9; verticalAlignment: Text.AlignVCenter }
                    onClicked: win.showEditorPanel = !win.showEditorPanel
                }

                // Trạng thái kết nối + Model ID (mono)
                RowLayout {
                    spacing: 6
                    Rectangle {
                        width: 7; height: 7; radius: 3.5
                        color: studio.isRunning ? studio.palette.accent : (studio.appConfig.has_api_key ? studio.palette.ragGreen : studio.palette.ragAmber)
                    }
                    Text {
                        text: studio.appConfig.model || "qwen3.8-flash"
                        color: studio.palette.textMuted
                        font.family: studio.monoFont
                        font.pixelSize: 11
                    }
                }

                // Nút Cài đặt & Kỹ năng .md
                Button {
                    implicitWidth: 28; implicitHeight: 28
                    ToolTip.visible: hovered; ToolTip.text: "Cài đặt, Kỹ năng .md, Style Reference & API"
                    background: Rectangle { radius: 5; color: parent.hovered ? studio.palette.surfaceHover : "transparent" }
                    contentItem: IconGlyph { anchors.centerIn: parent; name: "settings"; width: 15; height: 15; strokeColor: studio.palette.textMuted }
                    onClicked: { settingsDrawer.activeSection = 0; settingsDrawer.open() }
                }

                // Đổi giao diện Sáng / Tối
                Button {
                    implicitWidth: 28; implicitHeight: 28
                    ToolTip.visible: hovered; ToolTip.text: "Giao diện Sáng / Tối"
                    background: Rectangle { radius: 5; color: parent.hovered ? studio.palette.surfaceHover : "transparent" }
                    contentItem: IconGlyph { anchors.centerIn: parent; name: studio.uiTheme === "dark" ? "sun" : "moon"; width: 15; height: 15; strokeColor: studio.palette.textMuted }
                    onClicked: studio.toggleUiTheme()
                }

                // Bật/tắt thanh Cài đặt phải khi cửa sổ hẹp
                Button {
                    visible: win.width < 1040
                    implicitWidth: 28; implicitHeight: 28
                    background: Rectangle { radius: 5; color: win.showRightInspector ? studio.palette.surfaceAlt : "transparent" }
                    contentItem: IconGlyph { anchors.centerIn: parent; name: "panel"; width: 15; height: 15; strokeColor: studio.palette.textMuted }
                    onClicked: win.showRightInspector = !win.showRightInspector
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }

        // ==================== KHÔNG GIAN LÀM VIỆC 3 CỘT THOÁNG SẠCH ====================
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // Cột trái gọn (Chế độ + Nguồn)
            LeftDock {
                id: leftDock
                Layout.preferredWidth: win.width >= 1120 ? 218 : 190
                Layout.fillHeight: true
                onRequestAddFiles: addFilesDialog.open()
                onRequestLoadPptx: openPptxDialog.open()
                onRequestExportCsv: exportCsvDialog.open()
                onRequestOpenSettings: function(sec) {
                    settingsDrawer.activeSection = sec
                    settingsDrawer.open()
                }
            }

            // Cột giữa: Một việc chính một màn hình (Slide Preview + Prompt tự do + Live strip)
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: 22; Layout.rightMargin: 22
                Layout.topMargin: 16; Layout.bottomMargin: 14
                spacing: 12

                // Tiêu đề slide + Nút Chạy AI nổi bật
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        Text {
                            Layout.fillWidth: true
                            text: studio.selectedSlide.title || studio.currentProjectName
                            color: studio.palette.text
                            font.family: studio.sansFont
                            font.pixelSize: 16
                            font.weight: Font.Bold
                            elide: Text.ElideRight
                        }
                        Text {
                            text: "Slide " + (studio.selectedSlideIndex + 1) + " / " + Math.max(1, studio.slidesList.length)
                                  + " · " + (studio.isRunning ? ("Đang chạy: " + studio.currentStep) : "Live view")
                            color: studio.palette.textMuted
                            font.family: studio.sansFont
                            font.pixelSize: 11
                        }
                    }

                    // Nút tạo khung mẫu nhanh (chữ gọn)
                    Button {
                        visible: win.width >= 940 && !studio.isRunning
                        implicitHeight: 34; text: "Khung mẫu"
                        background: Rectangle { radius: 6; color: parent.hovered ? studio.palette.surfaceHover : studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { text: parent.text; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11; leftPadding: 11; rightPadding: 11; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.generateDemoPlan()
                    }

                    // Nút Chạy AI / Dịch / Dừng
                    Button {
                        implicitHeight: 34
                        text: studio.isRunning ? "Dừng" : (studio.reportMode === "translate_pptx" ? "Dịch PPTX" : "Chạy AI")
                        background: Rectangle {
                            radius: 7
                            color: studio.isRunning ? studio.palette.ragRed : (parent.hovered ? studio.palette.accentHover : studio.palette.accent)
                        }
                        contentItem: Text {
                            text: parent.text
                            color: studio.isRunning ? "#FFFFFF" : "#111418"
                            font.family: studio.sansFont
                            font.pixelSize: 12
                            font.weight: Font.Bold
                            leftPadding: 18; rightPadding: 18
                            verticalAlignment: Text.AlignVCenter
                            horizontalAlignment: Text.AlignHCenter
                        }
                        onClicked: {
                            if (studio.isRunning) studio.stopPipeline()
                            else studio.runWithPrompt(freePromptInput.text)
                        }
                    }
                }

                // Khung Slide Preview lớn (chiếm trọn tâm điểm thị giác như Demo v2)
                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 220
                    radius: 8
                    color: studio.palette.statusBg
                    border.width: 1
                    border.color: studio.palette.border

                    SlidePreview {
                        anchors.fill: parent
                        anchors.margins: 6
                        slideData: studio.selectedSlide
                        slideTheme: studio.activeSlideTheme
                        slideIndex: studio.selectedSlideIndex
                        totalSlides: studio.slidesList.length
                        isProcessing: studio.selectedSlideIndex === studio.currentProcessingSlide
                        slideSizeKey: studio.reportSettings.slide_size || "16:9"
                    }
                }

                // Ô PROMPT TỰ DO TÙY CHỌN — HIỆN RÕ Ở KHU CHÍNH CHO MỌI TÍNH NĂNG (SPEC 19)
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 6

                    Rectangle {
                        Layout.fillWidth: true
                        height: 44
                        radius: 8
                        color: studio.palette.surface
                        border.width: 1
                        border.color: freePromptInput.activeFocus ? studio.palette.accent : studio.palette.border

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12; anchors.rightMargin: 10
                            spacing: 10

                            IconGlyph { name: "edit"; width: 15; height: 15; strokeColor: studio.palette.textMuted }

                            TextField {
                                id: freePromptInput
                                Layout.fillWidth: true
                                text: studio.userPrompt
                                placeholderText: studio.reportMode === "translate_pptx"
                                    ? "Prompt tự do (không bắt buộc) — ví dụ: giữ nguyên thuật ngữ SCADA, văn phong kỹ thuật ngắn gọn..."
                                    : "Prompt tự do (không bắt buộc) — ví dụ: sửa slide này theo code mới, viết thành hướng dẫn..."
                                color: studio.palette.text
                                placeholderTextColor: studio.palette.textMuted
                                font.family: studio.sansFont
                                font.pixelSize: 12
                                background: Item {}
                                onEditingFinished: studio.setUserPrompt(text)
                                onAccepted: studio.runWithPrompt(text)
                            }

                            Button {
                                implicitHeight: 26; text: "Mẫu"
                                ToolTip.visible: hovered; ToolTip.text: "Chọn mẫu lệnh sửa sẵn"
                                background: Rectangle { radius: 5; color: win.showPromptPresets ? studio.palette.surfaceAlt : "transparent" }
                                contentItem: Text { text: parent.text; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11; leftPadding: 6; rightPadding: 6; verticalAlignment: Text.AlignVCenter }
                                onClicked: win.showPromptPresets = !win.showPromptPresets
                            }

                            Button {
                                implicitHeight: 28; text: "Gửi"
                                background: Rectangle { radius: 5; color: parent.hovered ? studio.palette.accentSoft : "transparent" }
                                contentItem: Text { text: parent.text; color: studio.palette.accent; font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.Bold; leftPadding: 8; rightPadding: 8; verticalAlignment: Text.AlignVCenter }
                                onClicked: studio.runWithPrompt(freePromptInput.text)
                            }
                        }
                    }

                    // Thanh mẫu lệnh sửa sẵn bấm chọn (ẩn gọn khi không cần — SPEC 17)
                    Flow {
                        visible: win.showPromptPresets
                        Layout.fillWidth: true; spacing: 5
                        Repeater {
                            model: studio.promptPresetsList
                            Rectangle {
                                height: 24; radius: 12
                                width: pLbl.implicitWidth + 16
                                color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border
                                Text { id: pLbl; anchors.centerIn: parent; text: modelData.name || ""; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10 }
                                MouseArea {
                                    anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        freePromptInput.text = modelData.prompt || ""
                                        studio.setUserPrompt(freePromptInput.text)
                                        win.showPromptPresets = false
                                    }
                                }
                            }
                        }
                    }
                }

                // Thanh LIVE gọn dưới prompt + dải thumbnail slide chuyển trang nhanh (Demo v2)
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        text: "LIVE"
                        color: studio.palette.accent
                        font.family: studio.monoFont
                        font.pixelSize: 10
                        font.weight: Font.Bold
                    }
                    Text {
                        Layout.fillWidth: true
                        text: (studio.isRunning ? ("Đang xử lý slide " + (studio.currentProcessingSlide + 1)) : studio.statusMessage)
                              + (studio.referencesList.length > 0 ? "   ✓ nguồn" : "")
                              + (studio.qaReport && studio.qaReport.score !== undefined ? ("   ✓ QC " + studio.qaReport.score + "/100") : "   ✓ QC")
                        color: studio.palette.textMuted
                        font.family: studio.sansFont
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }

                    // Dải thumbnail slide mini bên phải (bấm chọn slide trực tiếp như Demo v2)
                    Row {
                        spacing: 5
                        Repeater {
                            model: Math.min(8, studio.slidesList.length)
                            Rectangle {
                                width: 32; height: 20; radius: 4
                                property bool active: index === studio.selectedSlideIndex
                                color: active ? studio.palette.accentSoft : studio.palette.surfaceAlt
                                border.width: active ? 1.5 : 1
                                border.color: active ? studio.palette.accent : studio.palette.border
                                Text {
                                    anchors.centerIn: parent
                                    text: String(index + 1)
                                    color: active ? studio.palette.accent : studio.palette.textMuted
                                    font.family: studio.monoFont; font.pixelSize: 9; font.weight: active ? Font.Bold : Font.Normal
                                }
                                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: studio.selectSlide(index) }
                            }
                        }
                    }
                }

                // Khung sửa slide chi tiết (ẩn mặc định để giữ không gian thoáng; mở khi cần)
                SlideEditor {
                    visible: win.showEditorPanel
                    Layout.fillWidth: true
                    Layout.preferredHeight: 205
                }
            }

            // Cột phải gọn sắc (Cài đặt + Token + Xuất báo cáo)
            RightInspector {
                visible: win.showRightInspector
                Layout.preferredWidth: win.width >= 1180 ? 248 : 220
                Layout.fillHeight: true
                onRequestExport: exportFolderDialog.open()
                onRequestOpenSettings: function(sec) {
                    settingsDrawer.activeSection = sec
                    settingsDrawer.open()
                }
            }
        }
    }

    // Toast nhẹ góc dưới phải
    Rectangle {
        visible: win.toastMessage.length > 0
        anchors.bottom: parent.bottom; anchors.right: parent.right
        anchors.bottomMargin: 14; anchors.rightMargin: 16
        width: Math.min(380, toastTxt.implicitWidth + 24)
        height: toastTxt.implicitHeight + 14
        radius: 6
        color: studio.palette.surface
        border.width: 1.5
        border.color: win.toastLevel === "error" ? studio.palette.ragRed : (win.toastLevel === "warn" ? studio.palette.ragAmber : (win.toastLevel === "ok" ? studio.palette.ragGreen : studio.palette.accent))
        z: 99
        Text {
            id: toastTxt; anchors.fill: parent; anchors.margins: 7
            text: win.toastMessage; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 10; wrapMode: Text.WordWrap
        }
    }
}
