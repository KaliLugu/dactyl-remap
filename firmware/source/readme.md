# Dactyl Pico (handwired, un seul Raspberry Pi Pico)

- Rangées R0-R5 : GP16-GP21 (R5 = pouces)
- Colonnes droite C0-C5 : GP0-GP5 ; gauche C6-C11 : GP11 → GP6 (GP11 = bord extérieur, GP6 = centre)
- Diodes COL2ROW

    make handwired/dactyl_pico:vial      # avec Vial (remappage sans reflasher)
    make handwired/dactyl_pico:default

Bootloader : double appui sur RESET, ou maintenir Échap (gauche) en branchant,
ou Fn + Échap (QK_BOOT).

## Compiler et flasher depuis le site de remappage

    python3 serve.py      # édite la keymap, « Enregistrer » écrit keymaps/vial/keymap.c
    python3 flash.py      # compile (vial-qmk + gcc ARM, ou Docker) et flashe

`flash.py` passe le Pico en bootloader par USB grâce à la commande raw HID de
`dactyl_pico.c` : plus besoin d'appuyer sur le clavier, sauf la première fois
(le firmware déjà flashé ne connaît pas encore cette commande).
