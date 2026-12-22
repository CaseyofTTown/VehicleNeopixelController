package jones.software.esp_led_controller.userinterface

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Dashboard
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Tune
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import jones.software.esp_led_controller.viewmodel.ControllerViewModel

private enum class MainTab(
    val title: String
) {
    Dashboard("Dashboard"),
    Effects("Effects"),
    Settings("Settings"),
    Advanced("Advanced")
}

@Composable
fun MainScreen(
    viewModel: ControllerViewModel,
    onDisconnect: () -> Unit
) {

    var selectedTab by remember {
        mutableStateOf(MainTab.Dashboard)
    }

    DisposableEffect(selectedTab) {

        viewModel.setDashboardVisible(
            selectedTab == MainTab.Dashboard
        )

        onDispose {
            viewModel.setDashboardVisible(false)
        }
    }

    Scaffold(
        modifier = Modifier.fillMaxSize(),

        bottomBar = {

            NavigationBar {

                NavigationBarItem(
                    selected = selectedTab == MainTab.Dashboard,
                    onClick = {
                        selectedTab = MainTab.Dashboard
                    },
                    icon = {
                        Icon(
                            imageVector = Icons.Filled.Dashboard,
                            contentDescription = null
                        )
                    },
                    label = {
                        Text("Dashboard")
                    }
                )

                NavigationBarItem(
                    selected = selectedTab == MainTab.Effects,
                    onClick = {
                        selectedTab = MainTab.Effects
                    },
                    icon = {
                        Icon(
                            imageVector = Icons.Filled.AutoAwesome,
                            contentDescription = null
                        )
                    },
                    label = {
                        Text("Effects")
                    }
                )

                NavigationBarItem(
                    selected = selectedTab == MainTab.Settings,
                    onClick = {
                        selectedTab = MainTab.Settings
                    },
                    icon = {
                        Icon(
                            imageVector = Icons.Filled.Settings,
                            contentDescription = null
                        )
                    },
                    label = {
                        Text("Settings")
                    }
                )

                NavigationBarItem(
                    selected = selectedTab == MainTab.Advanced,
                    onClick = {
                        selectedTab = MainTab.Advanced
                    },
                    icon = {
                        Icon(
                            imageVector = Icons.Filled.Tune,
                            contentDescription = null
                        )
                    },
                    label = {
                        Text("Advanced")
                    }
                )
            }
        }

    ) { padding ->

        when (selectedTab) {

            MainTab.Dashboard -> {
                DashboardScreen(
                    viewModel = viewModel,
                    contentPadding = padding
                )
            }

            MainTab.Effects -> {
                EffectsScreen(
                    viewModel = viewModel,
                    contentPadding = padding
                )
            }

            MainTab.Settings -> {
                SettingsScreen(
                    viewModel = viewModel,
                    contentPadding = padding
                )
            }

            MainTab.Advanced -> {
                AdvancedScreen(
                    viewModel = viewModel,
                    contentPadding = padding,
                    onDisconnected = onDisconnect

                )
            }
        }
    }
}