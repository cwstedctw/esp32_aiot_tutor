import QtQuick
import QtQuick.Controls
import "."

Button {
    id: root
    text: "🛑 停 止 / STOP"
    height: 64
    enabled: false

    background: Rectangle {
        radius: Theme.radius
        color: root.enabled
            ? (root.pressed ? "#B91C1C" : (root.hovered ? "#DC2626" : Theme.danger))
            : "#7F1D1D"
        border.width: 2
        border.color: root.enabled ? "#FCA5A5" : "#4B0F0F"
        opacity: root.enabled ? 1.0 : 0.5

        // Wiggle when pressed
        SequentialAnimation on rotation {
            id: wiggle
            running: false
            NumberAnimation { to:  2; duration: 60 }
            NumberAnimation { to: -2; duration: 60 }
            NumberAnimation { to:  0; duration: 60 }
        }

        Connections {
            target: root
            function onPressed() { wiggle.start() }
        }
    }

    contentItem: Text {
        text: root.text
        color: "#FFFFFF"
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontLg
        font.bold: true
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
}
