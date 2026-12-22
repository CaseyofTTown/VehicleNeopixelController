package jones.software.esp_led_controller.userinterface

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import jones.software.esp_led_controller.ble.BleManager
import jones.software.esp_led_controller.viewmodel.ControllerViewModel

/**
 * Advanced controller management and read-only diagnostics.
 *
 * No direct BLE calls in Compose: all actions go through ControllerViewModel.
 * The caller owns navigation. onDisconnected should return to Devices.
 * contentPadding is supplied by the parent Scaffold, avoiding overlap.
 *
 * Reboot is intentionally not exposed until the ESP firmware implements
 * and acknowledges the reboot command reliably.
 */
@Composable
fun AdvancedScreen(
    viewModel: ControllerViewModel,
    contentPadding: PaddingValues,
    onDisconnected: () -> Unit = {}
) {
    val info by viewModel.deviceInfo.collectAsStateWithLifecycle()
    val capabilities by viewModel.capabilities.collectAsStateWithLifecycle()
    val status by viewModel.status.collectAsStateWithLifecycle()
    val authenticated by viewModel.authenticated.collectAsStateWithLifecycle()
    val connection by viewModel.connectionState.collectAsStateWithLifecycle()
    val busy by viewModel.busy.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()
    val showReleaseWarning by viewModel.showReleaseWarning.collectAsStateWithLifecycle()

    val connected = connection == BleManager.ConnectionState.READY
    val canManage = connected && authenticated && !busy
    val details = info?.optJSONObject("data")
    val power = status?.optJSONObject("power")

    if (showReleaseWarning) {
        AlertDialog(
            onDismissRequest = viewModel::cancelReleaseOwnership,
            title = { Text("Release controller ownership?") },
            text = {
                Text(
                    "This deletes ble_owner.json on the ESP32 and makes it available " +
                            "for a new owner to provision. Your installed animations and " +
                            "lighting settings remain unchanged. Only do this when " +
                            "transferring ownership or replacing your phone."
                )
            },
            confirmButton = {
                TextButton(
                    enabled = canManage,
                    onClick = {
                        viewModel.confirmReleaseOwnership()
                        // ViewModel handles disconnect after the ESP acknowledges.
                    }
                ) { Text("Release Ownership", color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = {
                TextButton(onClick = viewModel::cancelReleaseOwnership) { Text("Cancel") }
            }
        )
    }

    Column(
        modifier = Modifier.fillMaxSize().padding(contentPadding)
            .verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text("Advanced", style = MaterialTheme.typography.headlineSmall)
        if (!message.isNullOrBlank()) {
            Text(message.orEmpty(), style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.primary)
        }

        AdvancedSection("Controller information") {
            AdvancedValue("Name", details?.optString("device_name").orPlaceholder())
            AdvancedValue("Device ID", details?.optString("device_id").orPlaceholder())
            AdvancedValue("Provisioning", details?.optString("provisioning").orPlaceholder())
            AdvancedValue("Protocol", details?.optInt("protocol")?.toString() ?: "Unknown")
            AdvancedValue("Connection", connection.name.replace('_', ' '))
            AdvancedValue("Authenticated", if (authenticated) "Yes" else "No")
            AdvancedValue("LED zones", capabilities?.optInt("zone_count")?.toString() ?: "Unknown")
        }

        AdvancedSection("Diagnostics") {
            AdvancedValue("Vehicle mode", status?.optString("mode").orPlaceholder())
            AdvancedValue("Moving", status?.optBoolean("moving")?.yesNo() ?: "Unknown")
            AdvancedValue("Current effect", status?.optString("effect").orPlaceholder())
            AdvancedValue("Effect category", status?.optString("effect_type").orPlaceholder())
            AdvancedValue("Demo active", status?.optBoolean("demo_active")?.yesNo() ?: "Unknown")
            AdvancedValue("IMU connected", status?.optBoolean("imu_connected")?.yesNo() ?: "Unknown")
            AdvancedValue("Configured LEDs", power?.optInt("configured_leds")?.toString() ?: "Unknown")
            AdvancedValue("Estimated current", power?.optDouble("estimated_ma")?.let { "%.0f mA".format(it) } ?: "Unknown")
            AdvancedValue("LED budget", power?.optInt("budget_ma")?.let { "$it mA" } ?: "Unknown")
            Text("Power values are software estimates, not measurements.",
                style = MaterialTheme.typography.bodySmall)
            OutlinedButton(
                onClick = viewModel::refreshStatus,
                enabled = canManage,
                modifier = Modifier.fillMaxWidth()
            ) { Text("Refresh Diagnostics") }
        }

        AdvancedSection("Maintenance") {
            OutlinedButton(
                onClick = viewModel::refreshAll,
                enabled = canManage,
                modifier = Modifier.fillMaxWidth()
            ) { Text("Refresh Controller Data") }
            OutlinedButton(
                onClick = viewModel::reloadSettings,
                enabled = canManage,
                modifier = Modifier.fillMaxWidth()
            ) { Text("Reload Settings from ESP32") }
            Text(
                "Reboot will be available after the ESP32 firmware supports a " +
                        "confirmed reboot command. Reload does not reinitialize LED hardware.",
                style = MaterialTheme.typography.bodySmall
            )
        }

        AdvancedSection("Connection") {
            Button(
                onClick = {
                    viewModel.disconnect()
                    onDisconnected()
                },
                enabled = connected && !busy,
                modifier = Modifier.fillMaxWidth()
            ) { Text("Disconnect Controller") }
            Text("Disconnecting leaves the ESP32 running its current lighting configuration.",
                style = MaterialTheme.typography.bodySmall)
        }

        AdvancedSection("Ownership") {
            Text("Danger zone", fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.error)
            OutlinedButton(
                onClick = viewModel::requestReleaseOwnership,
                enabled = canManage,
                modifier = Modifier.fillMaxWidth()
            ) { Text("Release Ownership", color = MaterialTheme.colorScheme.error) }
            Text("Requires an authenticated owner. A confirmation is required before deleting the ESP32 ownership file.",
                style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun AdvancedSection(title: String, content: @Composable ColumnScope.() -> Unit) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            HorizontalDivider()
            content()
        }
    }
}

@Composable
private fun AdvancedValue(label: String, value: String) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(label, modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
        Spacer(Modifier.width(12.dp))
        Text(value, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
    }
}

private fun String?.orPlaceholder(): String = this?.takeIf { it.isNotBlank() } ?: "Unknown"
private fun Boolean.yesNo(): String = if (this) "Yes" else "No"
