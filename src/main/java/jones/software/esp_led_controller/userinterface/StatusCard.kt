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
fun StatusCard(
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
                text = "Controller Status",
                style = MaterialTheme.typography.titleLarge
            )

            HorizontalDivider()

            StatusRow(
                "Mode",
                status?.optString("mode", "Unknown")
                    ?: "Unknown"
            )

            StatusRow(
                "Effect",
                status?.optString("effect", "None")
                    ?: "None"
            )

            StatusRow(
                "Effect Type",
                status?.optString("effect_type", "Unknown")
                    ?: "Unknown"
            )
        }
    }
}