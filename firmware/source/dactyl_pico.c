// SPDX-License-Identifier: GPL-2.0-or-later
#include "quantum.h"

#ifdef VIA_ENABLE
#    include "via.h"

/* Passage en bootloader depuis l'ordinateur, sans toucher au clavier (utilisé par flash.py).
 * Vial bloque la commande VIA standard tant que le clavier n'est pas déverrouillé ; celle-ci
 * exige une séquence précise pour ne jamais se déclencher par accident.
 * Paquet raw HID (32 octets) : 0xD0 'B' 'O' 'O' 'T' ... */
#    define DACTYL_CMD_BOOTLOADER 0xD0

void raw_hid_receive_kb(uint8_t *data, uint8_t length) {
    if (length >= 5 && data[0] == DACTYL_CMD_BOOTLOADER && data[1] == 'B' && data[2] == 'O' && data[3] == 'O' && data[4] == 'T') {
        reset_keyboard();
        return;
    }
    data[0] = id_unhandled;
}
#endif
