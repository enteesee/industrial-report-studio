import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Trình sửa trực tiếp nội dung slide (Form + JSON cấu trúc + Undo/Redo + Code QC)
Rectangle {
    id: editorRoot
    color: studio.palette.surface
    border.width: 1
    border.color: studio.palette.border
    radius: 5

    property bool showJsonTab: false

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 8

        // Thanh công cụ editor
        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Text {
                text: "Sửa trực tiếp Slide " + (studio.selectedSlideIndex + 1)
                color: studio.palette.text
                font.pixelSize: 12
                font.weight: Font.DemiBold
            }

            Item { Layout.fillWidth: true }

            // Nút chuyển Form / JSON
            Rectangle {
                height: 24; width: 104; radius: 4
                color: studio.palette.surfaceAlt
                border.width: 1; border.color: studio.palette.border
                RowLayout {
                    anchors.fill: parent; anchors.margins: 2; spacing: 2
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; radius: 3
                        color: !editorRoot.showJsonTab ? studio.palette.accent : "transparent"
                        Text {
                            anchors.centerIn: parent; text: "Form"
                            color: !editorRoot.showJsonTab ? "#FFFFFF" : studio.palette.textMuted
                            font.pixelSize: 10; font.weight: Font.DemiBold
                        }
                        MouseArea { anchors.fill: parent; onClicked: editorRoot.showJsonTab = false }
                    }
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; radius: 3
                        color: editorRoot.showJsonTab ? studio.palette.accent : "transparent"
                        Text {
                            anchors.centerIn: parent; text: "JSON"
                            color: editorRoot.showJsonTab ? "#FFFFFF" : studio.palette.textMuted
                            font.pixelSize: 10; font.weight: Font.DemiBold
                        }
                        MouseArea { anchors.fill: parent; onClicked: editorRoot.showJsonTab = true }
                    }
                }
            }

            // Nút Hoàn tác / Làm lại
            Button {
                implicitHeight: 24; implicitWidth: 30
                enabled: studio.canUndo
                ToolTip.visible: hovered; ToolTip.text: "Hoàn tác (Ctrl+Z)"
                background: Rectangle {
                    radius: 4; color: parent.hovered ? studio.palette.surfaceHover : studio.palette.surfaceAlt
                    border.width: 1; border.color: studio.palette.border
                }
                contentItem: IconGlyph {
                    anchors.centerIn: parent; name: "undo"
                    strokeColor: parent.enabled ? studio.palette.text : studio.palette.textMuted
                }
                onClicked: studio.undo()
            }
            Button {
                implicitHeight: 24; implicitWidth: 30
                enabled: studio.canRedo
                ToolTip.visible: hovered; ToolTip.text: "Làm lại (Ctrl+Y)"
                background: Rectangle {
                    radius: 4; color: parent.hovered ? studio.palette.surfaceHover : studio.palette.surfaceAlt
                    border.width: 1; border.color: studio.palette.border
                }
                contentItem: IconGlyph {
                    anchors.centerIn: parent; name: "redo"
                    strokeColor: parent.enabled ? studio.palette.text : studio.palette.textMuted
                }
                onClicked: studio.redo()
            }

            Button {
                implicitHeight: 24
                text: "Tách"
                ToolTip.visible: hovered; ToolTip.text: "Tách slide dài thành 2 slide"
                background: Rectangle {
                    radius: 4; color: parent.hovered ? studio.palette.surfaceHover : studio.palette.surfaceAlt
                    border.width: 1; border.color: studio.palette.border
                }
                contentItem: Text {
                    text: parent.text; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 10
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; leftPadding: 7; rightPadding: 7
                }
                onClicked: studio.splitCurrentSlide(studio.selectedSlideIndex)
            }

            Button {
                implicitHeight: 24
                enabled: studio.selectedSlideIndex + 1 < studio.slidesList.length
                text: "Gộp"
                ToolTip.visible: hovered; ToolTip.text: "Gộp với slide kế tiếp"
                background: Rectangle {
                    radius: 4; color: parent.hovered ? studio.palette.surfaceHover : studio.palette.surfaceAlt
                    border.width: 1; border.color: studio.palette.border
                }
                contentItem: Text {
                    text: parent.text; color: parent.enabled ? studio.palette.text : studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; leftPadding: 7; rightPadding: 7
                }
                onClicked: studio.mergeSlideWithNext(studio.selectedSlideIndex)
            }

            Button {
                implicitHeight: 24
                text: "QC Code"
                background: Rectangle {
                    radius: 4; color: parent.hovered ? studio.palette.surfaceHover : studio.palette.surfaceAlt
                    border.width: 1; border.color: studio.palette.border
                }
                contentItem: Text {
                    text: parent.text; color: studio.palette.text; font.pixelSize: 10; font.weight: Font.DemiBold
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; leftPadding: 8; rightPadding: 8
                }
                onClicked: studio.runLocalCodeQc()
            }
        }

        // Tab Form trực tiếp
        Flickable {
            visible: !editorRoot.showJsonTab
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: formCol.implicitHeight + 8
            clip: true
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            ColumnLayout {
                id: formCol
                width: parent.width - 6
                spacing: 7

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    ColumnLayout {
                        Layout.preferredWidth: 165
                        spacing: 3
                        Text { text: "Bố cục (14 mẫu)"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10 }
                        ComboBox {
                            id: layoutCombo
                            Layout.fillWidth: true; implicitHeight: 28
                            model: studio.layoutsList
                            textRole: "name"
                            currentIndex: {
                                var cur = String(studio.selectedSlide.layout || "agenda")
                                for (var i = 0; i < studio.layoutsList.length; i++) {
                                    if (studio.layoutsList[i].id === cur) return i
                                }
                                return 0
                            }
                            onActivated: function(idx) {
                                if (idx >= 0 && idx < studio.layoutsList.length)
                                    studio.updateCurrentSlideField("layout", studio.layoutsList[idx].id)
                            }
                            background: Rectangle {
                                radius: 4; color: studio.palette.surfaceAlt
                                border.width: 1; border.color: studio.palette.border
                            }
                            contentItem: Text {
                                leftPadding: 8; text: layoutCombo.displayText
                                color: studio.palette.text; font.pixelSize: 11; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3
                        Text { text: "Tiêu đề slide"; color: studio.palette.textMuted; font.pixelSize: 10 }
                        TextField {
                            id: titleInput
                            Layout.fillWidth: true; implicitHeight: 28
                            text: studio.selectedSlide.title || ""
                            color: studio.palette.text; font.pixelSize: 12
                            background: Rectangle {
                                radius: 4; color: studio.palette.surfaceAlt
                                border.width: 1; border.color: titleInput.activeFocus ? studio.palette.accent : studio.palette.border
                            }
                            onEditingFinished: studio.updateCurrentSlideField("title", text)
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true; spacing: 3
                    Text { text: "Kết luận điều hành (Conclusion)"; color: studio.palette.textMuted; font.pixelSize: 10 }
                    TextField {
                        id: conclInput
                        Layout.fillWidth: true; implicitHeight: 28
                        text: studio.selectedSlide.conclusion || ""
                        color: studio.palette.text; font.pixelSize: 11
                        background: Rectangle {
                            radius: 4; color: studio.palette.surfaceAlt
                            border.width: 1; border.color: conclInput.activeFocus ? studio.palette.accent : studio.palette.border
                        }
                        onEditingFinished: studio.updateCurrentSlideField("conclusion", text)
                    }
                }

                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 3
                        Text { text: "Các ý chính (mỗi dòng 1 bullet)"; color: studio.palette.textMuted; font.pixelSize: 10 }
                        TextArea {
                            id: bulletsArea
                            Layout.fillWidth: true; Layout.preferredHeight: 72
                            text: (studio.selectedSlide.bullets || []).join("\n")
                            color: studio.palette.text; font.pixelSize: 11; wrapMode: TextArea.Wrap
                            background: Rectangle {
                                radius: 4; color: studio.palette.surfaceAlt
                                border.width: 1; border.color: bulletsArea.activeFocus ? studio.palette.accent : studio.palette.border
                            }
                            onEditingFinished: studio.updateCurrentSlideField("bullets_text", text)
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 3
                        Text { text: "Ghi chú diễn giả (Speaker Notes)"; color: studio.palette.textMuted; font.pixelSize: 10 }
                        TextArea {
                            id: notesArea
                            Layout.fillWidth: true; Layout.preferredHeight: 72
                            text: studio.selectedSlide.notes || ""
                            color: studio.palette.text; font.pixelSize: 11; wrapMode: TextArea.Wrap
                            background: Rectangle {
                                radius: 4; color: studio.palette.surfaceAlt
                                border.width: 1; border.color: notesArea.activeFocus ? studio.palette.accent : studio.palette.border
                            }
                            onEditingFinished: studio.updateCurrentSlideField("notes", text)
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true; spacing: 3
                    Text { text: "Trích dẫn nguồn (Source)"; color: studio.palette.textMuted; font.pixelSize: 10 }
                    TextField {
                        id: srcInput
                        Layout.fillWidth: true; implicitHeight: 26
                        text: studio.selectedSlide.source || ""
                        color: studio.palette.text; font.pixelSize: 10
                        background: Rectangle {
                            radius: 4; color: studio.palette.surfaceAlt
                            border.width: 1; border.color: srcInput.activeFocus ? studio.palette.accent : studio.palette.border
                        }
                        onEditingFinished: studio.updateCurrentSlideField("source", text)
                    }
                }
            }
        }

        // Tab JSON chi tiết (cho KPI, bảng, biểu đồ, quy trình, mốc thời gian, rủi ro)
        ColumnLayout {
            visible: editorRoot.showJsonTab
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 6

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                TextArea {
                    id: jsonArea
                    text: studio.selectedSlideJson
                    color: studio.palette.text
                    font.family: studio.monoFont
                    font.pixelSize: 10
                    wrapMode: TextArea.NoWrap
                    background: Rectangle {
                        radius: 4; color: studio.palette.bg
                        border.width: 1; border.color: studio.palette.border
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: "Áp dụng JSON Slide"
                    implicitHeight: 26
                    background: Rectangle {
                        radius: 4; color: parent.hovered ? studio.palette.accentHover : studio.palette.accent
                    }
                    contentItem: Text {
                        text: parent.text; color: "#FFFFFF"; font.pixelSize: 11; font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; leftPadding: 12; rightPadding: 12
                    }
                    onClicked: studio.updateCurrentSlideJson(jsonArea.text)
                }
            }
        }
    }
}
