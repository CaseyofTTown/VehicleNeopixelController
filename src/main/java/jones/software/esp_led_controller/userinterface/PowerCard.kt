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
fun PowerCard(
    status: JSONObject?
) {

    val power = status?.optJSONObject("power")

    Card(
        modifier = Modifier.fillMaxWidth()
    ) {

        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {

            Text(
                text = "Power Management",
                style = MaterialTheme.typography.titleLarge
            )

            HorizontalDivider()

            StatusRow(
                "Configured LEDs",
                power?.optInt("configured_leds")
                    ?.toString()
                    ?: "Unknown"
            )

            StatusRow(
                "Requested",
                "${power?.optDouble("requested_ma") ?: 0.0} mA"
            )

            StatusRow(
                "Estimated",
                "${power?.optDouble("estimated_ma") ?: 0.0} mA"
            )

            StatusRow(
                "Budget",
                "${power?.optInt("budget_ma") ?: 0} mA"
            )

            StatusRow(
                "Power Scale",
                "${power?.optDouble("power_scale") ?: 1.0}"
            )
        }
    }
}