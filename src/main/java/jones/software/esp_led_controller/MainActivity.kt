package jones.software.esp_led_controller

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import jones.software.esp_led_controller.ui.theme.ESP_LED_ControllerTheme
import jones.software.esp_led_controller.userinterface.DevicesScreen
import jones.software.esp_led_controller.userinterface.MainScreen
import jones.software.esp_led_controller.viewmodel.ControllerViewModel


class MainActivity : ComponentActivity() {
    private val controllerViewModel: ControllerViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        setContent {
            ESP_LED_ControllerTheme {


                // 3. Survives screen rotations & process death (unlike plain remember)
                var controllerOpen by rememberSaveable {
                    mutableStateOf(false)
                }

                if (controllerOpen) {
                    MainScreen(
                        viewModel = controllerViewModel,
                        onDisconnect = {
                            controllerOpen = false
                            controllerViewModel.disconnect()
                        }
                    )
                } else {
                    DevicesScreen(
                        viewModel = controllerViewModel,
                        onOpenController = {
                            controllerOpen = true
                        }
                    )
                }
            }
        }
    }
}

