package jones.software.esp_led_controller.userinterface

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import jones.software.esp_led_controller.viewmodel.ControllerViewModel
import org.json.JSONArray
import org.json.JSONObject

/** Displays installed effects from the ESP, not hardcoded filenames.
 * Each category has independent random/selected settings in settings.json.
 * Selecting a file sends play_effect, which also sets its mode to selected.
 * Saving to flash is a separate action. No BLE operations in this Composable.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EffectsScreen(viewModel: ControllerViewModel, contentPadding: PaddingValues) {
    val catalog by viewModel.effects.collectAsStateWithLifecycle()
    val settings by viewModel.settings.collectAsStateWithLifecycle()
    val status by viewModel.status.collectAsStateWithLifecycle()
    val authenticated by viewModel.authenticated.collectAsStateWithLifecycle()
    val busy by viewModel.busy.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()
    val categories = listOf("startup", "idle", "driving")
    val labels = listOf("Startup", "Parked", "Driving")
    var selectedTab by remember { mutableIntStateOf(1) }
    val kind = categories[selectedTab]
    val modeKey = when (kind) {
        "startup" -> "startup_effect_mode"
        "driving" -> "driving_effect_mode"
        else -> "idle_effect_mode"
    }
    val presetKey = when (kind) {
        "startup" -> "startup_effect"
        "driving" -> "driving_preset"
        else -> "parked_preset"
    }
    val mode = settings?.optString(modeKey, "selected") ?: "selected"
    val selected = settings?.optString(presetKey, "") ?: ""
    val currentEffect = status?.optString("effect", "") ?: ""
    val currentType = status?.optString("effect_type", "") ?: ""
    val moving = status?.optBoolean("moving", false) ?: false
    val parked = status?.optString("mode", "parked") == "parked" && !moving
    val entries = remember(catalog, kind) { catalog?.optJSONArray(kind).asNames() }
    val enabled = authenticated && !busy

    Column(Modifier.fillMaxSize().padding(contentPadding)) {
        Text("Animations", style = MaterialTheme.typography.headlineSmall,
            modifier = Modifier.padding(start = 16.dp, top = 12.dp, bottom = 8.dp))
        PrimaryTabRow(selectedTabIndex = selectedTab) {
            labels.forEachIndexed { index, label ->
                Tab(selected = selectedTab == index, onClick = { selectedTab = index },
                    text = { Text(label) })
            }
        }
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item {
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text("Selection mode", fontWeight = FontWeight.SemiBold)
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Column {
                                Text(if (mode == "random") "Random rotation" else "Selected effect")
                                Text("Stored preset: ${selected.ifBlank { "None" }.friendlyName()}",
                                    style = MaterialTheme.typography.bodySmall)
                            }
                            Switch(checked = mode == "random", enabled = enabled,
                                onCheckedChange = { random ->
                                    viewModel.setSetting(modeKey, if (random) "random" else "selected")
                                })
                        }
                        Text("Changes stay in memory until Save Changes is pressed.",
                            style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
            if (!authenticated) item { Text("Connect and authenticate to manage animations.") }
            if (!message.isNullOrBlank()) item { Text(message ?: "", color = MaterialTheme.colorScheme.primary) }
            item {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("Available ${labels[selectedTab]} effects", style = MaterialTheme.typography.titleMedium)
                    TextButton(onClick = { viewModel.refreshAll() }, enabled = enabled) { Text("Refresh") }
                }
            }
            if (entries.isEmpty()) item { Text("No effects reported for this category.") }
            items(entries, key = { it }) { name ->
                val isSelected = selected == name
                val isPlaying = currentType == kind && currentEffect == name
                Card(Modifier.fillMaxWidth()) {
                    Row(Modifier.fillMaxWidth().padding(12.dp),
                        horizontalArrangement = Arrangement.SpaceBetween) {
                        Column(Modifier.weight(1f)) {
                            Text(name.friendlyName(), fontWeight = FontWeight.Medium)
                            if (isSelected) Text("Saved selection", style = MaterialTheme.typography.labelSmall)
                            if (isPlaying) Text("Currently playing", color = MaterialTheme.colorScheme.primary,
                                style = MaterialTheme.typography.labelSmall)
                        }
                        Button(
                            onClick = { viewModel.selectEffect(kind, name) },
                            enabled = enabled && (kind == "driving" || parked)
                        ) { Text(if (kind == "driving" && parked) "Set" else "Select") }
                    }
                }
            }
            if (kind == "driving" && parked) item {
                Text("Driving presets can be selected while parked. Preview playback is not implemented in the ESP firmware yet.",
                    style = MaterialTheme.typography.bodySmall)
            }
            if (kind != "driving" && !parked) item {
                Text("Startup and parked effects can only be selected while parked.",
                    style = MaterialTheme.typography.bodySmall)
            }
            item {
                Button(onClick = { viewModel.saveSettings() }, enabled = enabled,
                    modifier = Modifier.fillMaxWidth()) { Text("Save Changes") }
            }
        }
    }
}

private fun JSONArray?.asNames(): List<String> {
    if (this == null) return emptyList()
    return (0 until length()).mapNotNull { optString(it).takeIf(String::isNotBlank) }
}

private fun String.friendlyName(): String = replace('_', ' ').split(' ')
    .joinToString(" ") { word -> word.replaceFirstChar { it.uppercase() } }
