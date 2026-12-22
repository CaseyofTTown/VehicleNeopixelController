package jones.software.esp_led_controller.userinterface

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import org.json.JSONObject

@Composable
fun QuickActionsCard(
    status: JSONObject?,
    busy: Boolean,
    onRefresh: () -> Unit,
    onStartDemo: () -> Unit,
    onStopDemo: () -> Unit
) {

    val demoActive =
        status?.optBoolean("demo_active") == true

    Card(
        modifier = Modifier.fillMaxWidth()
    ) {

        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {

            Text(
                text = "Quick Actions",
                style = MaterialTheme.typography.titleLarge
            )

            HorizontalDivider()

            Button(
                modifier = Modifier.fillMaxWidth(),
                enabled = !busy,
                onClick = onRefresh
            ) {
                Text("Refresh Status")
            }

            Button(
                modifier = Modifier.fillMaxWidth(),
                enabled = !busy && !demoActive,
                onClick = onStartDemo
            ) {
                Text("Start Demo")
            }

            OutlinedButton(
                modifier = Modifier.fillMaxWidth(),
                enabled = !busy && demoActive,
                onClick = onStopDemo
            ) {
                Text("Stop Demo")
            }
        }
    }
}