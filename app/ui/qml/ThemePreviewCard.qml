import QtQuick
import QtQuick.Layouts

// Thẻ xem trước trực quan từng theme công nghiệp (vẽ từ token màu của theme)
Rectangle {
    id: card
    property var themeData: ({})
    property bool selected: false
    signal clicked()

    radius: 5
    color: selected ? studio.palette.accentSoft : studio.palette.surfaceAlt
    border.width: selected ? 2 : 1
    border.color: selected ? studio.palette.accent : studio.palette.border
    implicitHeight: 92

    Behavior on border.color { ColorAnimation { duration: 130 } }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 6
        spacing: 5

        // Miniature slide mockup vẽ trực tiếp bằng token theme
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 50
            radius: 3
            color: themeData.bg_color || "#1B2027"
            border.width: 1
            border.color: themeData.border_color || "#3B4654"
            clip: true

            // Thanh nhấn mảnh trên cùng
            Rectangle {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                height: 3
                color: themeData.accent_color || "#E86A17"
            }

            // Tiêu đề giả lập
            Rectangle {
                x: 6; y: 8; width: parent.width * 0.56; height: 4; radius: 1
                color: themeData.text_color || "#E6EDF3"
            }

            // 3 KPI card mini
            Row {
                x: 6; y: 17; spacing: 4
                width: parent.width - 12
                height: 24
                Repeater {
                    model: 3
                    Rectangle {
                        width: (parent.width - 8) / 3
                        height: 24
                        radius: 2
                        color: themeData.surface_color || "#232A33"
                        border.width: 1
                        border.color: themeData.border_color || "#3B4654"

                        Rectangle {
                            anchors.top: parent.top
                            anchors.left: parent.left
                            anchors.right: parent.right
                            height: 2
                            color: index === 0 ? "#2EA043" : (index === 1 ? (themeData.accent_color || "#E86A17") : "#F85149")
                        }
                        Rectangle {
                            x: 4; y: 7; width: parent.width * 0.55; height: 3
                            color: themeData.muted_color || "#9BA7B4"
                        }
                        Rectangle {
                            x: 4; y: 14; width: parent.width * 0.72; height: 4
                            color: themeData.text_color || "#E6EDF3"
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 5
            Rectangle {
                width: 9; height: 9; radius: 2
                color: themeData.accent_color || "#E86A17"
            }
            Text {
                Layout.fillWidth: true
                text: themeData.name || themeData.id || ""
                color: studio.palette.text
                font.family: studio.sansFont
                font.pixelSize: 11
                font.weight: selected ? Font.DemiBold : Font.Normal
                elide: Text.ElideRight
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: card.clicked()
    }
}
