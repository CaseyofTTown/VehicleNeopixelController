package jones.software.esp_led_controller.userinterface

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import jones.software.esp_led_controller.viewmodel.ControllerViewModel
import org.json.JSONObject

/**
 * Settings are read from the connected ESP32, not hardcoded as current values.
 * Only settings accepted by TruckController.process_ble_command are editable.
 * Slider values are staged locally and sent on release, not every drag frame.
 * Save Changes writes settings.json; other changes are in memory until saved.
 */
@Composable
fun SettingsScreen(viewModel: ControllerViewModel, contentPadding: PaddingValues) {
    val settings by viewModel.settings.collectAsStateWithLifecycle()
    val authenticated by viewModel.authenticated.collectAsStateWithLifecycle()
    val busy by viewModel.busy.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()
    val enabled = authenticated && !busy && settings != null

    Column(
        modifier = Modifier.fillMaxSize().padding(contentPadding)
            .verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text("Settings", style = MaterialTheme.typography.headlineSmall)
        if (!authenticated) {
            Text("Connect and authenticate to configure this controller.")
            return@Column
        }
        if (settings == null) {
            CircularProgressIndicator()
            return@Column
        }
        if (!message.isNullOrBlank()) Text(message ?: "", style = MaterialTheme.typography.bodySmall)

        SettingsGroup("Brightness") {
            BrightnessRow("Master", "master_brightness", settings, enabled, viewModel::setSetting)
            BrightnessRow("Parked", "parked_brightness", settings, enabled, viewModel::setSetting)
            BrightnessRow("Driving", "driving_brightness", settings, enabled, viewModel::setSetting)
        }
        SettingsGroup("Effect rotation") {
            DurationRow("Parked effect duration", "idle_effect_duration_ms", settings, enabled, viewModel::setSetting)
            DurationRow("Driving effect duration", "driving_effect_duration_ms", settings, enabled, viewModel::setSetting)
            Text("Random or selected effects are configured on the Animations page.",
                style = MaterialTheme.typography.bodySmall)
        }
        SettingsGroup("Transitions") {
            val type = settings?.optString("transition_type", "crossfade") ?: "crossfade"
            Text("Transition type")
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf("crossfade", "instant").forEach { option ->
                    FilterChip(
                        selected = type == option,
                        onClick = { viewModel.setSetting("transition_type", option) },
                        enabled = enabled,
                        label = { Text(option.replaceFirstChar { it.uppercase() }) }
                    )
                }
            }
            DurationRow("Crossfade duration", "transition_duration_ms", settings, enabled,
                viewModel::setSetting, minMs = 0)
        }
        SettingsGroup("System") {
            BooleanRow("Allow demo mode", "demo_mode_enabled", settings, enabled, viewModel::setSetting)
            Text("LED pin assignments, strip counts and motion settings are not editable over the current BLE command interface.",
                style = MaterialTheme.typography.bodySmall)
        }
        Button(onClick = viewModel::saveSettings, enabled = enabled, modifier = Modifier.fillMaxWidth()) {
            Text(if (busy) "Working..." else "Save Changes to Controller")
        }
        OutlinedButton(onClick = viewModel::reloadSettings, enabled = enabled,
            modifier = Modifier.fillMaxWidth()) { Text("Reload Saved Settings") }
        Text("Changes take effect in memory first. Save Changes writes them to the ESP32's settings.json.",
            style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun SettingsGroup(title: String, content: @Composable ColumnScope.() -> Unit) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            content()
        }
    }
}

@Composable
private fun BrightnessRow(
    title: String, key: String, settings: JSONObject?, enabled: Boolean,
    onChange: (String, Any) -> Unit
) {
    val serverValue = (settings?.optDouble(key, 1.0) ?: 1.0).toFloat().coerceIn(0f, 1f)
    var localValue by remember(key) { mutableFloatStateOf(serverValue) }
    var dragging by remember(key) { mutableStateOf(false) }
    LaunchedEffect(serverValue, dragging) { if (!dragging) localValue = serverValue }
    Column {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(title)
            Text("${(localValue * 100).toInt()}%")
        }
        Slider(
            value = localValue,
            onValueChange = { localValue = it; dragging = true },
            onValueChangeFinished = {
                dragging = false
                onChange(key, (localValue * 100).toInt() / 100.0)
            },
            valueRange = 0f..1f,
            enabled = enabled
        )
    }
}

@Composable
private fun BooleanRow(
    title: String, key: String, settings: JSONObject?, enabled: Boolean,
    onChange: (String, Any) -> Unit
) {
    val checked = settings?.optBoolean(key, false) ?: false
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(title, modifier = Modifier.weight(1f))
        Switch(checked = checked, enabled = enabled, onCheckedChange = { onChange(key, it) })
    }
}

@Composable
private fun DurationRow(
    title: String, key: String, settings: JSONObject?, enabled: Boolean,
    onChange: (String, Any) -> Unit, minMs: Int = 100
) {
    val serverMs = settings?.optInt(key, 500) ?: 500
    var text by remember(key) { mutableStateOf((serverMs / 1000.0).toString()) }
    var editing by remember(key) { mutableStateOf(false) }
    LaunchedEffect(serverMs, editing) { if (!editing) text = (serverMs / 1000.0).toString() }
    val parsed = text.toDoubleOrNull()
    val milliseconds = parsed?.times(1000.0)?.toLong()
    val valid = milliseconds != null && milliseconds in minMs.toLong()..3_600_000L
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        OutlinedTextField(
            value = text,
            onValueChange = { text = it; editing = true },
            label = { Text("$title (seconds)") },
            singleLine = true,
            enabled = enabled,
            isError = text.isNotBlank() && !valid,
            modifier = Modifier.fillMaxWidth()
        )
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
            TextButton(onClick = {
                if (valid) {
                    onChange(key, milliseconds!!.toInt())
                    editing = false
                }
            }, enabled = enabled && valid && editing) { Text("Apply") }
        }
    }
}
