package jones.software.esp_led_controller

sealed class AppDestination(
    val route: String,
    val title: String
) {
    object Devices : AppDestination(
        "devices",
        "Devices"
    )

    object Dashboard : AppDestination(
        "dashboard",
        "Dashboard"
    )

    object Effects : AppDestination(
        "effects",
        "Effects"
    )

    object Settings : AppDestination(
        "settings",
        "Settings"
    )

    object Advanced : AppDestination(
        "advanced",
        "Advanced"
    )
}