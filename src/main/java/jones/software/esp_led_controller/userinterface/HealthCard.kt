package jones.software.esp_led_controller.userinterface

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import org.json.JSONObject

@Composable
fun HealthCard(
    status: JSONObject?
) {

    Card(
        modifier = Modifier.fillMaxWidth()
    ) {

        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {

            Text(
                text = "System Health",
                style = MaterialTheme.typography.titleLarge
            )

            HorizontalDivider()

            StatusRow(
                "IMU Connected",
                yesNo(
                    status?.optBoolean("imu_connected")
                )
            )

            StatusRow(
                "Vehicle Moving",
                yesNo(
                    status?.optBoolean("moving")
                )
            )

            StatusRow(
                "Demo Active",
                yesNo(
                    status?.optBoolean("demo_active")
                )
            )

            StatusRow(
                "Bluetooth",
                yesNo(
                    status?.optBoolean("bluetooth_connected")
                )
            )
        }
    }

}
private fun yesNo(value: Boolean?): String {
    return when (value) {
        true -> "Yes"
        false -> "No"
        null -> "Unknown"
    }
}