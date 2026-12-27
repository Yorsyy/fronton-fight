#!/usr/bin/env python3
"""FRIENDS COMBAT - pack de audio.

  python3 fetch_audio.py             completa ./audio con lo que falte (lo baja ya hecho de tu repositorio;
                                     si no puede, lo reconstruye desde las fuentes)
  python3 fetch_audio.py --rebuild   lo rehace todo desde las fuentes originales (o solo una parte: --rebuild sfx, --rebuild playa)
  python3 fetch_audio.py --check     solo dice qué falta

Bajar lo ya hecho solo necesita Python 3.8+. Para reconstruir hacen falta además ffmpeg y:
  pip install numpy tinysoundfont

Fuentes (paquetes públicos de npm, comprobados con su huella sha512):
  efectos  game-sound-effects 0.2.5: grabaciones CC0 de Kenney, OpenGameArt y Freesound
  música   partitura propia (audio/score.py) tocada con GeneralUser GS 1.471 de S. Christian Collins
"""
import base64, hashlib, io, os, subprocess, sys, tarfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'audio')
READY = 'https://raw.githubusercontent.com/Yorsyy/fronton-fight/main/audio/'
RATE = 44100
PAD = 0.15                # los bucles llevan 0,15 s de más por cada lado: index.html recorta ahí y no se nota la costura

PACKS = {
    'sfx': ('https://registry.npmjs.org/game-sound-effects/-/game-sound-effects-0.2.5.tgz',
            'xDWIZOGOelE/BcsYra4cHv4xZxznXAFlvC4UtQLTHpQ1dUmyQtOsMt0c/S6McVIFMxfx/VKOSMh7qVa0Ednm8g=='),
    'sf2': ('https://registry.npmjs.org/generaluser/-/generaluser-1.47.1.tgz',
            'HLojVJe4MJk3Jatr0N4sHREeGyXNH75vU2RA3nNXBbqOmhpuccYByK7r8Dr7+uCpU5aCtKnT5xoK0m8P1/TWqg=='),
}
BGM = ['menu', 'select', 'fronton', 'calle', 'villa', 'pino', 'playa', 'zurich', 'guadaiza', 'fuente', 'tresb', 'victory']

I, O, S, R, U, N, D, C = 'impact-sounds/', 'opengameart/', 'sci-fi-sounds/', 'rpg-audio/', 'ui-audio/', 'interface-sounds/', 'digital-audio/', 'casino-audio/'
def L(src, db=0, at=0, rate=1, lp=0, hp=0, cut=0, skip=0):      # una capa de un efecto
    return dict(src=src, db=db, at=at, rate=rate, lp=lp, hp=hp, cut=cut, skip=skip)

# nombre -> capas. Un nombre acabado en _1, _2... es una variante: el juego las va alternando.
SFX = {
    'ui_move': [L(U + 'rollover2')], 'ui_ok': [L(N + 'confirmation_001'), L(I + 'impactPunch_medium_000', -5)], 'ui_back': [L(N + 'back_002')],
    'ui_toggle': [L(N + 'switch_002')], 'ui_pick': [L(I + 'impactPunch_heavy_001', -2), L(N + 'select_006', -4)], 'ui_skin': [L(R + 'cloth2'), L(N + 'select_001', -8)],
    'ui_start': [L(O + 'drum-5'), L(I + 'impactBell_heavy_002', -4), L(D + 'powerUp2', -10)], 'ui_deny': [L(N + 'error_004')],
    'bell': [L(I + 'impactBell_heavy_000'), L(I + 'impactBell_heavy_000', -3, 0.24)],
    'fight': [L(O + 'drum-4'), L(O + 'ground_slam-5', -1), L(I + 'impactBell_heavy_001', -4)],
    'time_tick': [L(O + 'clock_tick-3')], 'time_up': [L(I + 'impactBell_heavy_000'), L(I + 'impactBell_heavy_000', 0, 0.2), L(I + 'impactBell_heavy_000', 0, 0.4)],
    **{f'step_{i + 1}': [L(I + f'footstep_concrete_00{i}')] for i in range(4)},
    'jump_1': [L(R + 'cloth3', 0, rate=1.2), L(O + 'whoosh-5', -5, 0.02)], 'jump_2': [L(R + 'cloth4', 0, rate=1.15), L(O + 'whoosh-2', -5, 0.02)],
    'land_1': [L(I + 'impactSoft_medium_000'), L(I + 'footstep_concrete_001', -3)], 'land_2': [L(I + 'impactSoft_medium_002'), L(I + 'footstep_concrete_003', -3)],
    'fall': [L(I + 'impactSoft_heavy_001'), L(O + 'ground_slam-3', -4, 0.01), L(R + 'dropLeather', -5, 0.05)],
    'dj_rope': [L(O + 'whip-1', 0, cut=0.45), L(R + 'creak1', -4, 0.16)], 'dj_ball': [L(I + 'impactPunch_medium_002', 0, rate=1.25), L(O + 'spring-2', -7, 0.02)],
    'dj_sashimi': [L(R + 'knifeSlice2'), L(O + 'squish-3', -2, 0.09)], 'dj_bush': [L(O + 'leaves-1'), L(O + 'whoosh-5', -5)],
    'dj_peach': [L(O + 'pop-3'), L(O + 'squish-1', -2, 0.03, 1.15)], 'dj_dog': [L(O + 'dog-1', 0, rate=1.45), L(O + 'dog-4', -1, 0.17, 1.5)],
    'dj_sand': [L(I + 'footstep_snow_001', 0, rate=1.15), L(O + 'spray-1', -4, 0.02, 1.1), L(I + 'footstep_snow_003', -4, 0.14)],
    'swing_light_1': [L(O + 'whoosh-2')], 'swing_light_2': [L(O + 'whoosh-5')], 'swing_light_3': [L(O + 'whoosh-2', rate=1.18)],
    'swing_heavy_1': [L(O + 'whoosh-5', rate=0.62), L(R + 'cloth1', -6)], 'swing_heavy_2': [L(O + 'whoosh-2', rate=0.55), L(R + 'cloth2', -6)],
    'swing_special': [L(O + 'whoosh-4', 0, rate=1.5), L(R + 'cloth1', -4), L(O + 'whoosh-5', 0, 0.12, 0.5)],
    'swing_air_1': [L(O + 'whoosh-5', rate=0.85), L(R + 'cloth3', -7, rate=1.3)], 'swing_air_2': [L(O + 'whoosh-2', rate=0.78), L(R + 'cloth4', -7, rate=1.3)],
    'hit_light_1': [L(I + 'impactPunch_medium_000'), L(O + 'slap-1', -7, rate=1.1)], 'hit_light_2': [L(I + 'impactPunch_medium_001'), L(O + 'clap-2', -8)], 'hit_light_3': [L(I + 'impactPunch_medium_003'), L(O + 'slap-1', -8, rate=0.95)],
    'hit_heavy_1': [L(I + 'impactPunch_heavy_000'), L(O + 'ground_slam-3', -4), L(O + 'slap-1', -7, rate=0.8)], 'hit_heavy_2': [L(I + 'impactPunch_heavy_002'), L(I + 'impactSoft_heavy_000', -2, rate=0.85), L(O + 'clap-3', -7)],
    'hit_heavy_3': [L(I + 'impactPunch_heavy_004'), L(O + 'drum-1', -5), L(R + 'chop', -7)],
    'hit_special_1': [L(I + 'impactPunch_heavy_003', 0, rate=0.85), L(O + 'ground_slam-5', -1), L(I + 'impactWood_heavy_001', -5, 0.02), L(O + 'twig_snap-1', -6, 0.04)],
    'hit_special_2': [L(I + 'impactPunch_heavy_001', 0, rate=0.82), L(O + 'ground_slam-1', -1), L(I + 'impactPlank_medium_001', -6, 0.02), L(O + 'twig_snap-2', -6, 0.03, cut=0.35)],
    'hit_air_1': [L(I + 'impactPunch_medium_004', rate=0.9), L(O + 'whoosh-5', -5), L(I + 'impactSoft_heavy_002', -4, 0.02)], 'hit_air_2': [L(I + 'impactPunch_heavy_002', rate=1.15), L(O + 'whoosh-2', -5), L(O + 'slap-1', -7, 0.01)],
    'hit_tick_1': [L(I + 'impactSoft_medium_001')], 'hit_tick_2': [L(I + 'impactSoft_medium_003')], 'hit_tick_3': [L(I + 'impactGeneric_light_002')],
    'hit_ult_1': [L(I + 'impactPunch_heavy_004', rate=0.9), L(S + 'explosionCrunch_000', -7)], 'hit_ult_2': [L(I + 'impactPunch_heavy_000', rate=0.88), L(O + 'ground_slam-2', -3)],
    'block_1': [L(I + 'impactPlate_medium_000', cut=0.4), L(I + 'impactSoft_medium_000', 0)], 'block_2': [L(I + 'impactPlate_medium_002', cut=0.4), L(I + 'impactSoft_medium_002', 0)], 'block_3': [L(I + 'impactWood_medium_001'), L(I + 'impactPlate_light_001', -4, cut=0.4)],
    'guard_up': [L(R + 'dropLeather', rate=1.3, cut=0.3)],
    'guard_break': [L(I + 'impactGlass_heavy_000'), L(I + 'impactGlass_heavy_003', -2, 0.05), L(I + 'impactGlass_medium_002', -4, 0.12), L(I + 'impactPunch_heavy_001', 0), L(O + 'clang-1', -9, cut=0.9)],
    'gore_1': [L(O + 'squish-1')], 'gore_2': [L(O + 'squish-3')], 'gore_3': [L(O + 'squish-5'), L(O + 'splash-4', -9, 0.03)],
    'gore_big_1': [L(O + 'squish-2'), L(O + 'splash-4', -3, 0.05), L(O + 'twig_snap-1', -6, 0.02)], 'gore_big_2': [L(O + 'squish-4', rate=0.85), L(O + 'splash-2', -5, 0.04), L(R + 'knifeSlice', -8)],
    'ko': [L(I + 'impactPunch_heavy_003', 1, rate=0.7), L(O + 'ground_slam-5', 1, rate=0.8), L(O + 'twig_snap-1', -2, 0.03, 0.85), L(O + 'squish-2', -1, 0.06, 0.9), L(O + 'splash-1', -4, 0.14), L(S + 'lowFrequency_explosion_001', -4), L(O + 'squish-4', -5, 0.34)],
    'bones': [L(C + 'dice-throw-1', 0, rate=0.72), L(I + 'impactWood_light_001', -2, 0.03, 0.8), L(I + 'impactWood_light_003', -4, 0.16, 0.75), L(O + 'twig_snap-2', -5), L(O + 'squish-5', -6, 0.04)],
    'clash_start': [L(I + 'impactPunch_heavy_000', 0, rate=0.8), L(I + 'impactPunch_heavy_004', -1, 0.03, 0.9), L(I + 'impactMetal_heavy_001', -5), L(O + 'clang-2', -10), L(O + 'ground_slam-4', -1), L(O + 'whoosh-4', -8, cut=0.6)],
    'clash_mash_1': [L(I + 'impactSoft_heavy_003', rate=1.3, cut=0.2), L(R + 'creak3', -7, rate=1.3)], 'clash_mash_2': [L(I + 'impactPunch_medium_002', rate=1.2, cut=0.2), L(R + 'beltHandle1', -4)],
    'clash_mash_3': [L(I + 'impactGeneric_light_003'), L(I + 'impactSoft_medium_004', 0), L(R + 'beltHandle2', -5)], 'clash_mash_4': [L(I + 'impactSoft_heavy_004', rate=1.25, cut=0.2), L(R + 'handleSmallLeather', -4)],
    'clash_draw': [L(I + 'impactPlate_heavy_002'), L(O + 'whoosh-4', -4, rate=1.4), L(I + 'impactPunch_heavy_002', -2)],
    'clash_break': [L(I + 'impactGlass_heavy_002', -2), L(I + 'impactMetal_heavy_003', -3), L(O + 'whoosh-5', 0, rate=0.5), L(O + 'whip-1', -5, cut=0.4)],
    'clash_final': [L(I + 'impactPunch_heavy_003', 1, 0.03, 0.72), L(S + 'explosionCrunch_003', -3, 0.03), L(O + 'ground_slam-5', 0, 0.03, 0.85), L(O + 'squish-2', -4, 0.08), L(O + 'twig_snap-1', -5, 0.06)],
    'ult_ready': [L(O + 'chime-3', 0, rate=1.2, cut=0.9), L(D + 'powerUp7', -9)], 'ult_cast': [L(O + 'magic-2', 0, rate=0.8), L(S + 'forceField_002', -5), L(O + 'drum-5', -3)],
    'ult_on': [L(S + 'lowFrequency_explosion_001', 0), L(O + 'whoosh-4', -4, rate=1.3), L(S + 'forceField_000', -5)], 'ult_off': [L(D + 'phaserDown2', -4, rate=0.8), L(O + 'whoosh-5', 0, rate=0.6)],
    'ult_cut': [L(N + 'glitch_002'), L(I + 'impactGlass_medium_001', -4)],
    'electric_cast': [L(O + 'drink-3', 0), L(O + 'electric-1', -2, 0.3, 1.1, cut=0.8)], 'electric_on': [L(O + 'thunder-1', 0, rate=1.25, cut=1.6), L(O + 'electric-1', -3, 0, 1.2, cut=0.7), L(I + 'impactPunch_heavy_004', -2)],
    'mist_cast': [L(O + 'wind-3', 0), L(O + 'magic-4', -7)], 'mist_on': [L(O + 'splash-3', -2, cut=1.4), L(O + 'whoosh-4', -2)], 'wave': [L(O + 'ocean_wave-2', 0, rate=1.35), L(O + 'splash-5', -3), L(O + 'whoosh-4', -5)],
    'trader_cast': [L(O + 'typing-1', 0, cut=0.65, skip=0.3), L(D + 'twoTone1', -9, 0.1), L(R + 'handleCoins', -3, 0.35)], 'trader_on': [L(O + 'cash-1', 1), L(C + 'chips-collide-1', -4, 0.1), L(O + 'bell-1', -7)],
    'candle_up': [L(R + 'handleCoins2', 0, rate=1.2), L(N + 'confirmation_002', -6, rate=1.1)], 'candle_down': [L(C + 'chips-collide-2', 0, rate=0.9), L(D + 'pepSound4', -9, rate=0.8)],
    'dragon_cast': [L(O + 'roar-4', -2, rate=0.8), L(O + 'wing_flap-2', 0, 0.15), L(O + 'wing_flap-2', 0, 0.42, 0.9)], 'dragon_on': [L(O + 'roar-2', 1, cut=1.9), L(S + 'explosionCrunch_002', -6), L(O + 'wing_flap-2', -2)],
    'fire': [L(S + 'thrusterFire_002', 0, cut=0.85), L(O + 'campfire-2', -4, 0, 1.1, cut=1.0), L(O + 'whoosh-4', -4, rate=0.9)],
    'gun_cast': [L(O + 'reload-2', 0), L(R + 'metalClick', -4, 0.05), L(O + 'reload-1', -1, 0.42)], 'gun_on': [L(O + 'reload-4', 1), L(I + 'impactMetal_light_001', -4), L(O + 'drum-1', -3)],
    'shot_1': [L(O + 'turret-2'), L(O + 'gunshot-4', -5, rate=1.25, cut=0.22)], 'shot_2': [L(O + 'turret-2', rate=1.06), L(O + 'gunshot-3', -6, rate=1.25, cut=0.22)], 'shot_3': [L(O + 'turret-2', rate=0.95), L(O + 'gunshot-4', -5, rate=1.15, cut=0.22)],
    'stab': [L(R + 'drawKnife3', -3, rate=1.4, cut=0.25), L(O + 'squish-5', 0, 0.1, 1.2), L(O + 'dog-3', -4, 0.2, 1.3)], 'growl': [L(O + 'zombie-2', -3, rate=0.72, cut=1.0), L(O + 'roar-1', 0, 0.25, 0.92, cut=1.7), L(O + 'squish-2', -5, 0.1, 0.7)],
    'beast_on': [L(O + 'roar-3', 1, cut=1.6), L(O + 'ground_slam-5', 0), L(O + 'dog-5', -5, 0, 0.6)], 'claw_1': [L(R + 'knifeSlice', 0, rate=0.9), L(O + 'dog-2', -4, rate=0.62)], 'claw_2': [L(R + 'knifeSlice2', 0, rate=0.85), L(O + 'roar-5', -4)],
    'bite': [L(O + 'roar-4', 0), L(O + 'eat-1', -1, 0.18, 0.8, cut=0.3), L(O + 'twig_snap-1', -4, 0.22)], 'bark': [L(O + 'dog-2', 0, rate=1.15), L(O + 'dog-5', 0, 0.24, 1.2)],
    'engine': [L(O + 'car_start-1', -3, 0, 1.35, cut=0.9), L(S + 'spaceEngineLow_001', 0, 0.35, 1.5, cut=1.0), L(S + 'engineCircular_001', -5, 0.3, 1.3, cut=1.0)],
    'clank': [L(S + 'impactMetal_003'), L(I + 'impactMetal_heavy_000', -1), L(S + 'doorClose_001', -3)], 'mech_on': [L(S + 'doorClose_000', 0), L(I + 'impactMetal_heavy_002', 0, 0.12), L(S + 'impactMetal_001', -2, 0.24), L(S + 'lowFrequency_explosion_001', -3, 0.24), L(D + 'powerUp8', -10, 0.2)],
    'mech_step': [L(I + 'impactMetal_heavy_004', -3, rate=0.8), L(O + 'ground_slam-3', 0, rate=0.9)], 'servo': [L(S + 'doorOpen_001', 0, rate=1.6, cut=0.3), L(O + 'whoosh-5', -2, rate=0.6)],
    'missile': [L(S + 'thrusterFire_001', 0, cut=0.6), L(S + 'laserLarge_002', -8, rate=0.7), L(O + 'whoosh-4', -2, rate=1.3)], 'boom_1': [L(S + 'explosionCrunch_004', cut=1.4), L(O + 'ground_slam-5', -1)], 'boom_2': [L(S + 'explosionCrunch_001'), L(O + 'ground_slam-1', -1)],
    'dj_cake': [L(O + 'squish-3', 0, rate=1.1), L(O + 'pop-2', -4, rate=0.8), L(O + 'splash-4', -7, 0.03, 1.2), L(R + 'handleCoins', -14, 0.05, 1.6, cut=0.2)],
    'jab': [L(R + 'drawKnife3', -5, rate=1.5, cut=0.2), L(O + 'squish-5', 0, 0.06, 1.2), L(I + 'impactPunch_medium_001', -5, 0.05)], 'milk_cast': [L(I + 'footstep_concrete_000', 0, rate=1.15), L(I + 'footstep_concrete_002', 0, 0.13, 1.15), L(O + 'whoosh-5', -5, 0.2, 0.8)],
    'milk_boil': [L(O + 'bubbles-2', 0, cut=1.1), L(O + 'drink-3', -4, 0.05, 0.8, cut=0.9), L(O + 'squish-2', -6, 0.5, 0.7)], 'milk_on': [L(O + 'splash-1', 0), L(O + 'zombie-4', -3, 0.08, 0.62, cut=1.3), L(O + 'squish-4', -2, 0, 0.7), L(O + 'ground_slam-3', -4)],
    'milk_shot': [L(O + 'water_flow-1', 0, 0.2, 1.25, cut=0.75), L(O + 'spray-2', -5, 0.22, 0.8, cut=0.6), L(O + 'squish-1', -5, 0, 0.8), L(O + 'splash-5', -6, 0.24, cut=0.6)],
    'splat_1': [L(O + 'splash-2', 0, cut=0.6), L(O + 'squish-3', -3, rate=0.9)], 'splat_2': [L(O + 'splash-4', 0, cut=0.6), L(O + 'squish-5', -2, rate=0.8)],
    'lechoso': [L('voz_lechoso', 4, 0, 0.88), L('voz_lechoso', -1, 0.012, 0.84), L('voz_lechoso', -9, 0.09, 0.86, lp=1800), L('voz_lechoso', -14, 0.19, 0.86, lp=1200),
                L(O + 'roar-3', -13, 0.05, 0.75, lp=1600, cut=1.4), L(O + 'bubbles-2', -12, 0.9, 0.8, cut=0.7), L(O + 'splash-1', -13, 0, 0.8, cut=0.5)],
    'slosh_1': [L(O + 'whoosh-5', 0, rate=0.7), L(O + 'squish-1', -3, 0.04, 0.8)], 'slosh_2': [L(O + 'whoosh-2', 0, rate=0.65), L(O + 'squish-4', -3, 0.03, 0.9, cut=0.4)], 'milk_step': [L(O + 'squish-5', 0, rate=0.75, cut=0.3), L(O + 'splash-4', -8, 0.02, 0.9, cut=0.3)],
    'crowd': [L(O + 'applause-1', 0, skip=1, cut=5.5), L(O + 'crowd-1', -5, skip=1, cut=5.5)],
}
# Bucles: suenan mientras dura su estado y se cortan con él.
LOOPS = {
    'loop_party': [L(O + 'crowd-1', 0, lp=2600, cut=7)],     'loop_heart': [L(O + 'heartbeat-1', 0, lp=900)], 'loop_electric': [L(O + 'electric-1', 0, cut=3)], 'loop_mist': [L(O + 'wind-1', 0, cut=4)],
    'loop_fire': [L(O + 'campfire-1', 0, cut=4)], 'loop_mech': [L(S + 'spaceEngineLow_002', 0, cut=3), L(S + 'engineCircular_000', -9, cut=3)],
    'loop_beast': [L(O + 'breath-3', 0, rate=0.7)], 'loop_trader': [L(O + 'typing-1', 0, cut=4)], 'loop_milk': [L(O + 'bubbles-1', 0, cut=3), L(O + 'cooking-2', -10, rate=0.7, cut=3)], 'loop_clash': [L(S + 'lowFrequency_explosion_000', -2, cut=1.8), L(R + 'creak2', -5, 0.1, 0.7), L(R + 'creak1', -7, 0.95, 0.7)],
}
LEVEL = {'lead': -18, 'second': -23, 'bass': -20.5, 'drums': -17, 'chords': -25, 'pad': -27.5, 'arp': -27.5}     # sonoridad de cada papel


def files():
    return [f'bgm/{n}.mp3' for n in BGM] + [f'sfx/{n}.mp3' for n in [*SFX, *LOOPS, 'sting_ko', 'sting_victory', 'sting_round']]


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'friends-combat'}), timeout=60) as r:
        return r.read()


def pack(name):                        # descarga (una vez) y comprueba la huella antes de abrir nada
    url, sha = PACKS[name]
    cache = os.path.join(HERE, '.audio-cache')
    os.makedirs(cache, exist_ok=True)
    path = os.path.join(cache, name + '.tgz')
    if not os.path.exists(path):
        print('bajando', url)
        data = get(url)
        with open(path, 'wb') as f:
            f.write(data)
    data = open(path, 'rb').read()
    if base64.b64encode(hashlib.sha512(data).digest()).decode() != sha:
        os.remove(path)
        raise SystemExit(f'{url}: la huella no coincide, no lo uso')
    return tarfile.open(fileobj=io.BytesIO(data))


def voice(name):                       # voz sintética grabada para el juego (ver CREDITOS.txt)
    path = os.path.join(OUT, name + '.mp3')
    return open(path, 'rb').read() if os.path.exists(path) else get(READY + name + '.mp3')


def rebuild(only=None):
    import numpy as np

    def db(x): return 10 ** (x / 20)

    def filt(x, lp=0, hp=0):            # paso bajo / alto suave por FFT
        f = np.fft.rfftfreq(len(x), 1 / RATE)
        g = np.ones_like(f)
        if lp: g /= np.sqrt(1 + (f / lp) ** 6)
        if hp: g *= np.sqrt(1 - 1 / (1 + (f / hp) ** 4))
        return np.fft.irfft(np.fft.rfft(x, axis=0) * (g if x.ndim == 1 else g[:, None]), len(x), axis=0)

    def loudness(x):                    # LUFS aproximados: ponderación K y puerta relativa
        f = np.maximum(np.fft.rfftfreq(len(x), 1 / RATE), 1)
        k = 1 / np.sqrt(1 + (45 / f) ** 4) * (1 + 0.585 / (1 + (1500 / f) ** 4))
        y = np.fft.irfft(np.fft.rfft(x, axis=0) * (k if x.ndim == 1 else k[:, None]), len(x), axis=0)
        p = y ** 2 if x.ndim == 1 else (y ** 2).sum(1)
        n = min(len(p), int(RATE * 0.4))
        b = p[:len(p) // n * n].reshape(-1, n).mean(1)
        b = b[b > b.max() * 1e-3]
        return -0.691 + 10 * np.log10(b.mean() + 1e-12)

    def save(name, x, kbps):
        path = os.path.join(OUT, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        ch = 1 if x.ndim == 1 else 2
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(RATE), '-ac', str(ch), '-i', '-', '-map_metadata', '-1',
                        '-c:a', 'libmp3lame', '-b:a', f'{kbps}k', path], input=x.astype('<f4').tobytes(), check=True)

    def wrap(x):                        # cola y cabeza repetidas alrededor del bucle
        n = int(PAD * RATE)
        return np.concatenate([x[-n:], x, x[:n]])

    # ---- efectos ----
    tar, raw = pack('sfx'), {}
    def clip(src):
        if src not in raw:
            data = voice(src) if src.startswith('voz_') else tar.extractfile(f'package/public/sounds/{src}.mp3').read()
            pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', '-', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-'], input=data, capture_output=True, check=True).stdout
            x = np.frombuffer(pcm, '<f4').astype(float)
            on = np.flatnonzero(np.abs(x) > np.abs(x).max() * 0.02)
            x = x[max(0, on[0] - 60):]                                        # sin silencio al principio: el golpe suena en su frame
            raw[src] = x / np.sqrt((np.sort(x ** 2)[-RATE // 8:]).mean()) * 0.2
        return raw[src]

    def mix(layers):
        out = np.zeros(int(RATE * 8))
        end = 0
        for l in layers:
            x = clip(l['src'])[int(l['skip'] * RATE):]
            if l['rate'] != 1:
                x = np.interp(np.arange(0, len(x) - 1, l['rate']), np.arange(len(x)), x)
            if l['cut']:
                x = x[:int(l['cut'] * RATE)].copy()
                n = min(len(x), int(RATE * min(0.25, l['cut'] * 0.4)))
                x[-n:] *= np.linspace(1, 0, n) ** 1.5
            if l['lp'] or l['hp']:
                x = filt(x, l['lp'], l['hp'])
            a = int(l['at'] * RATE)
            x = x[:len(out) - a]
            out[a:a + len(x)] += x * db(l['db'])
            end = max(end, a + len(x))
        return out[:end]

    def punch(x):                       # fuerza percibida: los 100 ms más intensos, con ponderación K
        f = np.maximum(np.fft.rfftfreq(len(x) + RATE, 1 / RATE), 1)
        y = np.fft.irfft(np.fft.rfft(x, len(x) + RATE) / np.sqrt(1 + (45 / f) ** 4) * (1 + 0.585 / (1 + (1500 / f) ** 4)), len(x) + RATE)
        n = RATE // 10
        c = np.concatenate([[0], np.cumsum(y ** 2)])
        return np.sqrt((c[n:] - c[:-n]).max() / n)

    def finish(x, level=0.2):           # todos igual de fuertes: el volumen de cada uno lo decide SOUND_BANK
        for _ in range(4):
            x = 0.93 * np.tanh(x * level / punch(x) / 0.93)
        n = min(len(x) // 3, int(RATE * 0.03))
        x[-n:] *= np.linspace(1, 0, n)
        return x

    for name, layers in SFX.items():
        if only and only != 'sfx' and not name.startswith(only): continue
        save(f'sfx/{name}.mp3', finish(mix(layers)), 80)
    for name, layers in LOOPS.items():
        if only and only != 'sfx' and not name.startswith(only): continue
        x = mix(layers)
        if name != 'loop_heart':                                             # el latido ya empieza y acaba en silencio
            n = int(RATE * 0.35)
            k = np.linspace(0, np.pi / 2, n)
            head, x = x[:n] * np.sin(k), x[n:].copy()
            x[-n:] = x[-n:] * np.cos(k) + head
        save(f'sfx/{name}.mp3', wrap(np.clip(x * 0.12 / (punch(x) if name == 'loop_heart' else np.sqrt((x ** 2).mean())), -0.95, 0.95)), 64)

    # ---- música ----
    import tinysoundfont
    sys.path.insert(0, OUT)
    import score
    sf2 = os.path.join(HERE, '.audio-cache', 'GeneralUser.sf2')
    if not os.path.exists(sf2):
        with open(sf2, 'wb') as f:
            f.write(pack('sf2').extractfile('package/GeneralUser.sf2').read())
    rng = np.random.default_rng(7)

    def play(prog, bank, events, length):         # events: (segundo, duración, nota, fuerza)
        syn = tinysoundfont.Synth(samplerate=RATE, gain=-12)
        syn.program_select(0, syn.sfload(sf2), bank, prog, bank == 128)
        cues = []
        for t, d, p, v in events:
            cues += [(int(t * RATE), 1, p, v), (int((t + d) * RATE), 0, p, 0)]
        cues.sort(key=lambda c: (c[0], c[1]))
        out, at = [], 0
        for when, on, p, v in cues + [(int(length * RATE), 2, 0, 0)]:
            if when > at:
                out.append(np.frombuffer(bytes(syn.generate(when - at)), '<f4').reshape(-1, 2).copy())
                at = when
            if on == 1: syn.noteon(0, p, v)
            elif on == 0: syn.noteoff(0, p)
        return np.concatenate(out).astype(float)

    n = int(RATE * 1.9)
    room = rng.standard_normal((n, 2)) * np.exp(-np.arange(n) / RATE * 4.2)[:, None]
    room[:int(RATE * 0.018)] = 0
    room = filt(room, 5200, 260)
    room /= np.sqrt((room ** 2).sum(0))

    def place(x, pan, rev, circular):
        a = (pan + 1) * np.pi / 4
        x = x.mean(1, keepdims=True) * 0.55 + x * 0.45
        x = x * np.array([np.cos(a), np.sin(a)]) * 1.414
        size = len(x) if circular else len(x) + n
        wet = np.fft.irfft(np.fft.rfft(x, size, axis=0) * np.fft.rfft(room, size, axis=0), size, axis=0)[:len(x)]
        return x + wet * rev

    def master(x, target):
        for _ in range(3):
            x = x * db(target - loudness(x))
            x = np.where(np.abs(x) > 0.7, np.sign(x) * (0.7 + 0.25 * np.tanh((np.abs(x) - 0.7) / 0.25)), x)
        return x

    for t in score.tracks():
        if only and only != t.name: continue
        six, size = 15 / t.bpm, int(round(t.bars * 16 * 15 / t.bpm * RATE))
        total = np.zeros((size, 2))
        for name, p in t.parts.items():
            ev = []
            for at, d, note, v in p['notes']:
                slack = 0 if p['role'] in ('drums', 'bass') else abs(rng.normal(0, 0.004))
                late = t.swing * six if int(at) % 2 else 0
                ev.append((at * six + late + slack, max(0.05, d * six), note, int(min(127, max(20, v + rng.normal(0, 3))))))
            x = play(p['prog'], p['bank'], ev, size / RATE + 3)
            loop = x[:size].copy()
            loop[:len(x) - size] += x[size:]                                  # la cola cae sobre el principio: bucle sin costura
            if p['role'] not in ('bass', 'drums'): loop = filt(loop, 0, 150)
            loop = place(loop, p['pan'], p['rev'], True)
            total += loop * db(LEVEL[p['role']] - loudness(loop))
        total = filt(total, 0, 32)
        save(f'bgm/{t.name}.mp3', wrap(master(total, -15)), 112)
        print('bgm', t.name, round(size / RATE, 3), 's')
    for name, (bpm, length, parts) in score.STINGS.items():
        if only and only != 'sfx' and not name.startswith(only): continue
        six = 15 / bpm
        total = np.zeros((int((length * six + 1.6) * RATE), 2))
        for prog, bank, level, pan, notes in parts:
            ev = [(a * six, d * six, score.pitch(p), v) for a, d, ps, v in notes for p in ps.split()]
            if not ev: continue
            x = place(play(prog, bank, ev, len(total) / RATE + 0.01)[:len(total)], pan, 0.35, False)
            total += x * db(level - loudness(x))
        total = master(total, -14)
        k = int(RATE * 0.5)
        total[-k:] *= np.linspace(1, 0, k)[:, None]
        save(f'sfx/{name}.mp3', total, 96)


def main():
    if '--rebuild' in sys.argv:
        k = sys.argv.index('--rebuild')
        rebuild(sys.argv[k + 1] if len(sys.argv) > k + 1 else None)
        if len(sys.argv) > k + 1: return print('hecho:', sys.argv[k + 1])
    missing = [f for f in files() if not os.path.exists(os.path.join(OUT, f))]
    if missing and '--check' not in sys.argv:
        print(f'faltan {len(missing)} archivos; los bajo de {READY}')
        try:
            for f in missing:
                data = get(READY + f)
                os.makedirs(os.path.dirname(os.path.join(OUT, f)), exist_ok=True)
                with open(os.path.join(OUT, f), 'wb') as out:
                    out.write(data)
        except OSError as err:
            print('no se puede:', err, '-> reconstruyo desde las fuentes')
            rebuild()
        missing = [f for f in files() if not os.path.exists(os.path.join(OUT, f))]
    print('faltan: ' + ', '.join(missing) if missing else f'pack completo: {len(files())} archivos en ./audio')
    return bool(missing)


if __name__ == '__main__':
    sys.exit(main())
