import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Nhật ký AI gọn sạch: tiến trình trực tiếp, bộ lọc chức năng, cột bảng rút gọn
Rectangle {
    id: logPanel
    objectName: "aiLogPanel"
    color: studio.palette.bg

    signal requestClose()
    property bool compactHeader: false

    function formatDur(ms) {
        var v = Number(ms || 0)
        if (v <= 0) return "—"
        if (v < 1000) return v + " ms"
        return (v / 1000.0).toFixed(1) + " s"
    }

    function formatTok(n) {
        var s = String(Math.max(0, Math.round(Number(n) || 0)))
        return s.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
    }

    function statusTone(st) {
        var s = String(st || "ok").toLowerCase()
        if (s === "error") return "red"
        if (s === "retry" || s === "running") return "amber"
        if (s === "cancelled") return "neutral"
        return "green"
    }

    function statusLabel(st) {
        var s = String(st || "ok").toLowerCase()
        if (s === "error") return "LỖI"
        if (s === "retry") return "LẠI"
        if (s === "running") return "CHẠY"
        if (s === "cancelled") return "DỪNG"
        return "OK"
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        // ==================== HEADER NHẬT KÝ GỌN ====================
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Rectangle {
                width: 26; height: 26; radius: 7
                color: studio.isAnyAiRunning ? studio.palette.accentSoft : studio.palette.surfaceRaised
                border.width: 1
                border.color: studio.isAnyAiRunning ? studio.palette.accentBorder : studio.palette.border
                IconGlyph {
                    anchors.centerIn: parent
                    name: "history"
                    width: 14; height: 14
                    strokeColor: studio.isAnyAiRunning ? studio.palette.accentFg : studio.palette.textSecondary
                }
            }

            Text {
                text: "Nhật ký AI"
                color: studio.palette.text
                font.family: studio.sansFont
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }

            StudioChip {
                text: String(studio.aiLogTotalCount)
                monospace: true
                tone: "neutral"
                implicitHeight: 19
                tooltipText: "Tổng số dòng nhật ký đã lưu"
            }

            StudioHelpTip {
                title: "Nhật ký AI"
                text: "Chỉ lưu metadata & tóm tắt đã ẩn bí mật cục bộ (tự giữ sau khi mở lại app)."
            }

            Item { Layout.fillWidth: true }

            StudioButton {
                objectName: "refreshAiLogBtn"
                iconName: "refresh"
                variant: "secondary"
                implicitWidth: 28; implicitHeight: 28; iconSize: 13
                tooltipText: "Làm mới nhật ký"
                onClicked: studio.refreshAiLog()
            }

            StudioButton {
                objectName: "clearAiLogBtn"
                text: "Xóa"
                iconName: "trash"
                variant: "secondary"
                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                enabled: studio.aiLogTotalCount > 0
                tooltipText: "Xóa toàn bộ nhật ký AI"
                onClicked: studio.clearAiLog()
            }

            StudioButton {
                visible: logPanel.compactHeader
                iconName: "x"
                variant: "ghost"
                implicitWidth: 28; implicitHeight: 28; iconSize: 14
                onClicked: logPanel.requestClose()
            }
        }

        // ==================== BANNER ĐANG CHẠY GỌN ====================
        Rectangle {
            id: runningBanner
            objectName: "aiLogRunningBanner"
            visible: studio.isAnyAiRunning
            Layout.fillWidth: true
            implicitHeight: runRow.implicitHeight + 14
            radius: DesignTokens.rMd
            color: studio.palette.accentSoft
            border.width: 1.5
            border.color: studio.palette.accent

            RowLayout {
                id: runRow
                anchors.fill: parent
                anchors.margins: 7
                spacing: 9

                Item {
                    width: 20; height: 20
                    Rectangle {
                        id: pulseOuter
                        anchors.centerIn: parent
                        width: 18; height: 18; radius: 9
                        color: "transparent"
                        border.width: 2
                        border.color: studio.palette.accent
                        opacity: 0.55
                        SequentialAnimation on scale {
                            running: runningBanner.visible && !DesignTokens.reduceMotion
                            loops: Animation.Infinite
                            NumberAnimation { from: 0.78; to: 1.15; duration: 750; easing.type: Easing.InOutSine }
                            NumberAnimation { from: 1.15; to: 0.78; duration: 750; easing.type: Easing.InOutSine }
                        }
                    }
                    Rectangle {
                        anchors.centerIn: parent
                        width: 8; height: 8; radius: 4
                        color: studio.palette.accent
                    }
                }

                StudioChip {
                    text: studio.activeAiFeatureLabel || "AI"
                    tone: "accent"
                    implicitHeight: 20
                }

                Text {
                    visible: studio.currentProcessingSlide >= 0
                    text: "Slide " + (studio.currentProcessingSlide + 1)
                    color: studio.palette.accentFg
                    font.family: studio.monoFont
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                }

                Text {
                    Layout.fillWidth: true
                    text: studio.activeAiStepLabel || studio.currentStep || "Đang xử lý..."
                    color: studio.palette.text
                    font.family: studio.sansFont
                    font.pixelSize: 12
                    font.weight: Font.Medium
                    elide: Text.ElideRight
                }

                StudioButton {
                    objectName: "aiLogStopBtn"
                    enabled: studio.isAnyAiRunning && !studio.isStopping && !studio.isChatStopping
                    text: (studio.isStopping || studio.isChatStopping) ? "Đang dừng…" : "Dừng"
                    iconName: "stop"
                    variant: "danger"
                    implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 11
                    onClicked: studio.stopAllAi()
                }
            }
        }

        // ==================== BỘ LỌC THEO CHỨC NĂNG ====================
        Flow {
            Layout.fillWidth: true
            spacing: 5
            Repeater {
                model: studio.aiLogFeatures
                StudioChip {
                    text: modelData.label
                    clickable: true
                    active: studio.aiLogFilter === modelData.id
                    implicitHeight: 24
                    onClicked: studio.setAiLogFilter(modelData.id)
                }
            }
        }

        // ==================== BẢNG NHẬT KÝ GỌN ====================
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: DesignTokens.rMd
            color: studio.palette.surfaceRaised
            border.width: 1
            border.color: studio.palette.border
            clip: true

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    height: 28
                    color: studio.palette.surfaceAlt
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10; anchors.rightMargin: 10
                        spacing: 8
                        Text { Layout.preferredWidth: 58; Layout.minimumWidth: 58; Layout.maximumWidth: 58; text: "GIỜ"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 88; Layout.minimumWidth: 88; Layout.maximumWidth: 88; text: "MỤC"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 120; Layout.minimumWidth: 120; Layout.maximumWidth: 120; text: "BƯỚC"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 102; Layout.minimumWidth: 102; Layout.maximumWidth: 102; text: "TOKEN"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 48; Layout.minimumWidth: 48; Layout.maximumWidth: 48; text: "TG"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.fillWidth: true; text: "CHI TIẾT"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 48; Layout.minimumWidth: 48; Layout.maximumWidth: 48; horizontalAlignment: Text.AlignRight; text: "TT"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }

                // Trạng thái trống 1 dòng
                Item {
                    visible: studio.aiLogEntries.length === 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 6
                        IconGlyph {
                            Layout.alignment: Qt.AlignHCenter
                            name: "history"; width: 22; height: 22
                            strokeColor: studio.palette.textMuted
                        }
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: "Chưa có nhật ký"
                            color: studio.palette.textMuted
                            font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.Medium
                        }
                    }
                }

                ListView {
                    id: logListView
                    objectName: "aiLogListView"
                    visible: studio.aiLogEntries.length > 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 0
                    model: studio.aiLogEntries
                    ScrollBar.vertical: StudioScrollBar {}

                    delegate: Rectangle {
                        width: ListView.view.width
                        implicitHeight: Math.max(42, rowContent.implicitHeight + 10)
                        color: index % 2 === 0 ? studio.palette.surfaceRaised : studio.palette.surface

                        Rectangle {
                            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                            height: 1; color: studio.palette.borderSubtle
                        }

                        RowLayout {
                            id: rowContent
                            anchors.left: parent.left; anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.leftMargin: 10; anchors.rightMargin: 10
                            spacing: 8

                            Text {
                                Layout.preferredWidth: 58; Layout.minimumWidth: 58; Layout.maximumWidth: 58
                                text: modelData.time_display || "—"
                                color: studio.palette.textMuted
                                font.family: studio.monoFont; font.pixelSize: 10
                            }

                            Item {
                                Layout.preferredWidth: 88; Layout.minimumWidth: 88; Layout.maximumWidth: 88
                                implicitHeight: 20
                                StudioChip {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.feature_label || modelData.feature || "AI"
                                    tone: modelData.status === "error" ? "red" : (modelData.status === "retry" ? "amber" : "accent")
                                    implicitHeight: 19
                                }
                            }

                            ColumnLayout {
                                Layout.preferredWidth: 120; Layout.minimumWidth: 120; Layout.maximumWidth: 120
                                spacing: 1
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.step || "—"
                                    color: studio.palette.text
                                    font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                                    elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.model || "—"
                                    color: studio.palette.textMuted
                                    font.family: studio.monoFont; font.pixelSize: 9
                                    elide: Text.ElideRight
                                }
                            }

                            ColumnLayout {
                                Layout.preferredWidth: 102; Layout.minimumWidth: 102; Layout.maximumWidth: 102
                                spacing: 1
                                Text {
                                    Layout.fillWidth: true
                                    text: (Number(modelData.total_tokens || 0) > 0)
                                          ? (logPanel.formatTok(modelData.prompt_tokens) + " → " + logPanel.formatTok(modelData.completion_tokens))
                                          : "—"
                                    color: studio.palette.textSecondary
                                    font.family: studio.monoFont; font.pixelSize: 10; font.weight: Font.Medium
                                    elide: Text.ElideRight
                                }
                                Text {
                                    visible: Number(modelData.reasoning_tokens || 0) > 0
                                    Layout.fillWidth: true
                                    text: "R: " + logPanel.formatTok(modelData.reasoning_tokens)
                                    color: studio.palette.accentFg
                                    font.family: studio.monoFont; font.pixelSize: 9
                                    elide: Text.ElideRight
                                }
                            }

                            Text {
                                Layout.preferredWidth: 48; Layout.minimumWidth: 48; Layout.maximumWidth: 48
                                text: logPanel.formatDur(modelData.duration_ms)
                                color: studio.palette.textSecondary
                                font.family: studio.monoFont; font.pixelSize: 10
                            }

                            Text {
                                Layout.fillWidth: true
                                text: modelData.summary || "—"
                                color: modelData.status === "error" ? studio.palette.ragRed : studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11
                                wrapMode: Text.Wrap
                                maximumLineCount: 2
                                elide: Text.ElideRight
                            }

                            Item {
                                Layout.preferredWidth: 48; Layout.minimumWidth: 48; Layout.maximumWidth: 48
                                implicitHeight: 20
                                StudioChip {
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: logPanel.statusLabel(modelData.status)
                                    monospace: true
                                    tone: logPanel.statusTone(modelData.status)
                                    implicitHeight: 19
                                }
                            }
                        }
                        MouseArea {
                            anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            ToolTip.visible: containsMouse && (modelData.summary || "").length > 0
                            ToolTip.delay: 350; ToolTip.timeout: 8000
                            ToolTip.text: modelData.summary || ""
                            onClicked: { logDetailDialog.fullText = modelData.summary || ""; logDetailDialog.open() }
                        }
                    }
                }
            }
        }
    }

    Dialog {
        id: logDetailDialog
        modal: true; anchors.centerIn: parent
        width: Math.min(720, logPanel.width - 40); height: Math.min(520, logPanel.height - 40)
        title: "Chi tiết nhật ký"
        property string fullText: ""
        contentItem: ColumnLayout {
            spacing: 8
            ScrollView { Layout.fillWidth: true; Layout.fillHeight: true
                TextArea { text: logDetailDialog.fullText; readOnly: true; wrapMode: TextArea.Wrap; font.family: studio.sansFont; font.pixelSize: 12; color: studio.palette.text; background: Item {} }
            }
            RowLayout { Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                StudioButton { text: "Sao chép"; implicitHeight: 28; onClicked: studio.copyTextToClipboard(logDetailDialog.fullText) }
                StudioButton { text: "Đóng"; implicitHeight: 28; onClicked: logDetailDialog.close() }
            }
        }
    }
}
