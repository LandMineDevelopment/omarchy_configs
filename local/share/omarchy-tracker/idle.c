// Report only seat idleness, even when a player inhibits screen locking.
#include <stdio.h>
#include <string.h>
#include <wayland-client.h>
#include "idle.h"

static struct wl_seat *seat;
static struct ext_idle_notifier_v1 *notifier;

static void global(void *data, struct wl_registry *registry, uint32_t id,
                   const char *interface, uint32_t version) {
    if (!seat && !strcmp(interface, wl_seat_interface.name))
        seat = wl_registry_bind(registry, id, &wl_seat_interface, 1);
    if (!notifier && !strcmp(interface, ext_idle_notifier_v1_interface.name) && version >= 2)
        notifier = wl_registry_bind(registry, id, &ext_idle_notifier_v1_interface, 2);
}
static void removed(void *data, struct wl_registry *registry, uint32_t id) {}
static void idled(void *data, struct ext_idle_notification_v1 *event) { puts("idle"); }
static void resumed(void *data, struct ext_idle_notification_v1 *event) { puts("active"); }

int main(void) {
    const struct wl_registry_listener globals = { global, removed };
    const struct ext_idle_notification_v1_listener events = { idled, resumed };
    struct wl_display *display = wl_display_connect(NULL);
    if (!display) return 1;
    struct wl_registry *registry = wl_display_get_registry(display);
    wl_registry_add_listener(registry, &globals, NULL);
    if (wl_display_roundtrip(display) < 0 || !seat || !notifier) {
        fputs("Wayland seat and ext-idle-notify v2 required\n", stderr);
        return 1;
    }
    struct ext_idle_notification_v1 *event =
        ext_idle_notifier_v1_get_input_idle_notification(notifier, 60000, seat);
    ext_idle_notification_v1_add_listener(event, &events, NULL);
    setvbuf(stdout, NULL, _IOLBF, 0);
    puts("ready");
    while (wl_display_dispatch(display) >= 0) {}
    return 1;
}
