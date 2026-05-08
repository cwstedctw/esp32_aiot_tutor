import QtQuick
import QtQuick.Controls
import "."

Rectangle {
    id: root
    // states: "connected" | "disconnected" | "running" | "mock"
    property string state_: "disconnected"
    property string label: ""

    radius: height / 2
    height: 36
    implicitWidth: row.implicitWidth + 28

    color: {
        switch (state_) {
            case "connected":    return "#16A34A20";
            case "disconnected": return "#EF444420";
            case "running":      return "#F59E0B20";
            case "mock":         return "#0EA5E920";
        }
        return Theme.surface;
    }
    border.width: 1
    border.color: {
        switch (state_) {
            case "connected":    return Theme.success;
            case "disconnected": return Theme.danger;
            case "running":      return Theme.warning;
            case "mock":         return Theme.accent;
        }
        return Theme.border;
    }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 8

        Rectangle {
            width: 12; height: 12
            radius: 6
            anchors.verticalCenter: parent.verticalCenter
            color: root.border.color

            SequentialAnimation on opacity {
                running: root.state_ === "running"
                loops: Animation.Infinite
                NumberAnimation { to: 0.3; duration: 600 }
                NumberAnimation { to: 1.0; duration: 600 }
            }
        }

        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: root.label
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontMd
        }
    }
}
