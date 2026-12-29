import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Panel Nhật ký AI — theo dõi trực tiếp AI đang làm gì, đến bước nào, lịch sử gọi theo từng chức năng (lưu local đã scrub bí mật)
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
        if (s === "retry") return "THỬ LẠI"
        if (s === "running") return "ĐANG CHẠY"
        if (s === "cancelled") return "ĐÃ DỪNG"
        return "OK"
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        // ==================== HEADER NHẬT KÝ AI ====================
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Rectangle {
                width: 28; height: 28; radius: 7
                color: studio.isAnyAiRunning ? studio.palette.accentSoft : studio.palette.surfaceRaised
                border.width: 1
                border.color: studio.isAnyAiRunning ? studio.palette.accentBorder : studio.palette.border
                IconGlyph {
                    anchors.centerIn: parent
                    name: "history"
                    width: 15; height: 15
                    strokeColor: studio.isAnyAiRunning ? studio.palette.accentFg : studio.palette.textSecondary
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                RowLayout {
                    spacing: 6
                    Text {
                        text: "Nhật ký AI"
                        color: studio.palette.text
                        font.family: studio.sansFont
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }
                    StudioChip {
                        text: String(studio.aiLogTotalCount) + " dòng"
                        monospace: true
                        tone: "neutral"
                        implicitHeight: 19
                    }
                    StudioChip {
                        visible: studio.isAnyAiRunning
                        text: "ĐANG XỬ LÝ"
                        monospace: true
                        tone: "accent"
                        implicitHeight: 19
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: "Chỉ lưu metadata & tóm tắt đã ẩn bí mật cục bộ (tự giữ sau khi mở lại app)"
                    color: studio.palette.textMuted
                    font.family: studio.sansFont
                    font.pixelSize: 11
                    elide: Text.ElideRight
                }
            }

            StudioButton {
                objectName: "refreshAiLogBtn"
                text: "Làm mới"
                iconName: "refresh"
                variant: "secondary"
                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                onClicked: studio.refreshAiLog()
            }

            StudioButton {
                objectName: "clearAiLogBtn"
                text: "Xóa log"
                iconName: "trash"
                variant: "secondary"
                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                enabled: studio.aiLogTotalCount > 0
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

        // ==================== BANNER ĐANG CHẠY TRỰC TIẾP (SPINNER/PULSE + NÚT DỪNG) ====================
        Rectangle {
            id: runningBanner
            objectName: "aiLogRunningBanner"
            visible: studio.isAnyAiRunning
            Layout.fillWidth: true
            implicitHeight: runRow.implicitHeight + 18
            radius: DesignTokens.rMd
            color: studio.palette.accentSoft
            border.width: 1.5
            border.color: studio.palette.accent

            RowLayout {
                id: runRow
                anchors.fill: parent
                anchors.margins: 9
                spacing: 10

                // Hiệu ứng pulse / spinner đang xử lý (tôn trọng reduceMotion)
                Item {
                    width: 22; height: 22
                    Rectangle {
                        id: pulseOuter
                        anchors.centerIn: parent
                        width: 20; height: 20; radius: 10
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
                        width: 9; height: 9; radius: 4.5
                        color: studio.palette.accent
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    RowLayout {
                        spacing: 6
                        StudioChip {
                            text: studio.activeAiFeatureLabel || "AI"
                            tone: "accent"
                            implicitHeight: 19
                        }
                        Text {
                            text: "Đang xử lý trực tiếp..."
                            color: studio.palette.accentFg
                            font.family: studio.sansFont
                            font.pixelSize: 11
                            font.weight: Font.Bold
                        }
                        Text {
                            visible: studio.currentProcessingSlide >= 0
                            text: "· Slide " + (studio.currentProcessingSlide + 1)
                            color: studio.palette.textSecondary
                            font.family: studio.monoFont
                            font.pixelSize: 11
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: studio.activeAiStepLabel || studio.currentStep || "Đang gọi mô hình AI..."
                        color: studio.palette.text
                        font.family: studio.sansFont
                        font.pixelSize: 12
                        font.weight: Font.Medium
                        wrapMode: Text.WordWrap
                    }
                }

                StudioButton {
                    objectName: "aiLogStopBtn"
                    text: "Dừng"
                    iconName: "stop"
                    variant: "danger"
                    implicitHeight: 30; fontSize: 11; iconSize: 12; horizontalPadding: 12
                    onClicked: studio.stopAllAi()
                }
            }
        }

        // ==================== BỘ LỌC THEO CHỨC NĂNG ====================
        Flow {
            Layout.fillWidth: true
            spacing: 6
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

        // ==================== DANH SÁCH DÒNG NHẬT KÝ AI ====================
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

                // Header cột bảng log
                Rectangle {
                    Layout.fillWidth: true
                    height: 30
                    color: studio.palette.surfaceAlt
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10; anchors.rightMargin: 10
                        spacing: 8
                        Text { Layout.preferredWidth: 62; text: "THỜI GIAN"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 86; text: "CHỨC NĂNG"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 124; text: "BƯỚC / MODEL"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 118; text: "TOKEN VÀO/RA"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 58; text: "THỜI LƯỢNG"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.fillWidth: true; text: "KẾT QUẢ / LỖI (ĐÃ ẨN BÍ MẬT)"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 66; horizontalAlignment: Text.AlignRight; text: "TRẠNG THÁI"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }

                // Trạng thái trống
                Item {
                    visible: studio.aiLogEntries.length === 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 6
                        IconGlyph {
                            Layout.alignment: Qt.AlignHCenter
                            name: "history"; width: 24; height: 24
                            strokeColor: studio.palette.textMuted
                        }
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: "Chưa có dòng Nhật ký AI nào cho bộ lọc hiện tại."
                            color: studio.palette.textSecondary
                            font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.Medium
                        }
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: "Mọi thao tác gọi AI (Tạo báo cáo, Sửa slide, Dịch, Style, Theme, Chat, Kết nối) sẽ hiện trực tiếp tại đây."
                            color: studio.palette.textMuted
                            font.family: studio.sansFont; font.pixelSize: 11
                        }
                    }
                }

                // Danh sách log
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
                        implicitHeight: Math.max(46, rowContent.implicitHeight + 12)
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

                            // Thời gian
                            Text {
                                Layout.preferredWidth: 62
                                text: modelData.time_display || "—"
                                color: studio.palette.textMuted
                                font.family: studio.monoFont; font.pixelSize: 10
                            }

                            // Chức năng
                            Item {
                                Layout.preferredWidth: 86
                                implicitHeight: 20
                                StudioChip {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.feature_label || modelData.feature || "AI"
                                    tone: modelData.status === "error" ? "red" : (modelData.status === "retry" ? "amber" : "accent")
                                    implicitHeight: 20
                                }
                            }

                            // Bước & Model
                            ColumnLayout {
                                Layout.preferredWidth: 124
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

                            // Token vào / ra (+ reasoning nếu có)
                            ColumnLayout {
                                Layout.preferredWidth: 118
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
                                    text: "suy luận: " + logPanel.formatTok(modelData.reasoning_tokens)
                                    color: studio.palette.accentFg
                                    font.family: studio.monoFont; font.pixelSize: 9
                                    elide: Text.ElideRight
                                }
                            }

                            // Thời lượng
                            Text {
                                Layout.preferredWidth: 58
                                text: logPanel.formatDur(modelData.duration_ms)
                                color: studio.palette.textSecondary
                                font.family: studio.monoFont; font.pixelSize: 10
                            }

                            // Kết quả / Lỗi đã scrub
                            Text {
                                Layout.fillWidth: true
                                text: modelData.summary || "—"
                                color: modelData.status === "error" ? studio.palette.ragRed : studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11
                                wrapMode: Text.Wrap
                                maximumLineCount: 3
                                elide: Text.ElideRight
                            }

                            // Trạng thái
                            Item {
                                Layout.preferredWidth: 66
                                implicitHeight: 20
                                StudioChip {
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: logPanel.statusLabel(modelData.status)
                                    monospace: true
                                    tone: logPanel.statusTone(modelData.status)
                                    implicitHeight: 20
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
