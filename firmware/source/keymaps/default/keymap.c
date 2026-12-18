// SPDX-License-Identifier: GPL-2.0-or-later
#include QMK_KEYBOARD_H

/*
 * Matrice 6 rangées x 12 colonnes, un seul Pico, diodes COL2ROW.
 *   Rangées R0-R5 : GP16-GP21 (R5 = pouces)
 *   C0-C5  : moitié droite, GP0-GP5   (C0 = bord extérieur droit, C5 = centre)
 *   C6-C11 : moitié gauche, GP11-GP6  (C6 = GP11, bord extérieur gauche ; C11 = GP6, centre)
 * Chaque ligne ci-dessous = une rangée, dans l'ordre C0 ... C11.
 * Les codes sont positionnels : avec un OS en AZERTY, KC_Q tape « a », etc.
 */

enum layers { _BASE, _FN };

const uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {
    [_BASE] = LAYOUT(
        KC_MINS, KC_0,    KC_9,    KC_8,    KC_7,    KC_6,    KC_ESC,  KC_1,    KC_2,    KC_3,    KC_4,    KC_5,
        KC_LBRC, KC_P,    KC_O,    KC_I,    KC_U,    KC_Y,    KC_TAB,  KC_Q,    KC_W,    KC_E,    KC_R,    KC_T,
        KC_QUOT, KC_SCLN, KC_L,    KC_K,    KC_J,    KC_H,    KC_LCTL, KC_A,    KC_S,    KC_D,    KC_F,    KC_G,
        KC_RSFT, KC_SLSH, KC_DOT,  KC_COMM, KC_M,    KC_N,    KC_LSFT, KC_Z,    KC_X,    KC_C,    KC_V,    KC_B,
        KC_NUHS, KC_RBRC, KC_RGHT, KC_UP,   KC_DOWN, KC_LEFT, KC_NUBS, KC_GRV,  KC_LGUI, KC_LALT, KC_EQL,  KC_APP,
        KC_ENT,  KC_DEL,  KC_RALT, MO(_FN), KC_PGUP, KC_PGDN, KC_SPC,  KC_BSPC, KC_LCTL, MO(_FN), KC_HOME, KC_END
    ),
    [_FN] = LAYOUT(
        KC_F11,  KC_F10,  KC_F9,   KC_F8,   KC_F7,   KC_F6,   QK_BOOT, KC_F1,   KC_F2,   KC_F3,   KC_F4,   KC_F5,
        KC_F12,  KC_PSCR, KC_END,  KC_UP,   KC_HOME, _______, _______, KC_MUTE, KC_VOLD, KC_VOLU, KC_MPLY, KC_MNXT,
        _______, KC_INS,  KC_RGHT, KC_DOWN, KC_LEFT, _______, KC_CAPS, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______
    ),
};
