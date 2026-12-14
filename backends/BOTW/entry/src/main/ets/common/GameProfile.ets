// What differs between the games this shell runs: names, colours, where the game data lies, the on-screen keys and
// which settings the game uses. The rest of ets/ is meant to be the same in every game's project, but this copy is ahead
// of the other shells (OoT, Z-A, Tears of the Kingdom): SettingsModel, SettingsPanel, PhoneControls, TouchStick,
// GameMenu, SaveStore and SavesPanel read HIDDEN_SETTINGS, SETTING_OVERRIDES, GAME_PRESETS, stickLabels, swipeLook and
// layoutName from here, pages/Game.ets reads sceneFps and sceneKeyThread, and the settings types live in
// components/Settings/SettingTypes.ets. A project taking those files needs these in its own GameProfile; its old
// behaviour is kept by HIDDEN_SETTINGS = [], SETTING_OVERRIDES = [], GAME_PRESETS = [], stickLabels = ['移动', '视角'],
// swipeLook = true, layoutName = '游戏定制', sceneFps = 30 and sceneKeyThread = 'render|totk-walk|logic|totk-walk'
// (docs/review/shell-mkw-survey.md 13).
import { KeySpec } from '../components/Controls/KeySpec';
import { Choice, SettingOption, Preset } from '../components/Settings/SettingTypes';

export class GameProfile {
  static readonly title: string = '塞尔达传说 旷野之息';
  static readonly short: string = '旷野之息';
  static readonly version: string = '1.8.2';                             // v917504 (assets/expected-botw-v917504.json)
  static readonly accent: string = '#3c6b4d';                           // the green of Hyrule's fields
  static readonly accent2: string = '#E8C36A';                          // the game's gold
  static readonly dataDir: string = 'game-botw';                          // files/<dataDir>/romfs.bin
  static readonly seed: string = 'android/shaders/botw917504/seed.vkpack';   // the Vulkan shader seed under files/
  // The RomFS image holds the game's data (Yaz0 / SARC containers); the runtime verifies the image on the first start
  // after a push (runtime/romfs.c), so no size is promised here (prepared/botw/romfs is not packed yet).
  static readonly firstBoot: string = '第一次启动会校验游戏数据，之后启动会快很多。';
  // Saves (components/Saves): each slot's progress file under the save root, as a pattern whose one group is the
  // slot number (no group: the game keeps one save at the root; '': not known yet, the save root counts as one save
  // when it has files). Breath of the Wild keeps one main save (Main/Sub/MainData) plus optional slots under the save
  // root; the pattern goes in once the file names are read on the phone.
  static readonly saveSlot: string = '';
  static readonly saveMarkers: string[] = [];
  static readonly saveExample: string = '';
  static readonly saveZip: string = 'BotW saves';
  // The on-screen controls (components/Controls): the sticks' captions (left, right), whether the free screen right of
  // the keys is a swipe camera (the right stick by distance; this game has a camera to turn, so true), the name of the
  // game's own key layout (设置 触屏按键布局, the game menu).
  static readonly stickLabels: string[] = ['移动', '视角'];
  static readonly swipeLook: boolean = true;
  static readonly layoutName: string = '旷野之息';
  // The scene the page reports to the system's game service (pages/Game.ets reportGameScene) beside the runtime's own
  // report (native-harmonyos/ohos/totk_napi.c gameperf_thread, ohos/ohos_gameperf.c); the system keeps whichever lands
  // last, so the two must agree. 60: the present clock the runtime fixes for this game (totk_napi.c) and the Switch 1
  // handheld rate. This is the display clock, independent of the game frame rate.
  // The key threads are the runtime's starting pair (the same for every game here).
  static readonly sceneFps: number = 60;
  static readonly sceneKeyThread: string = 'render|totk-walk|logic|totk-walk';
  // The touch input mode (a reserved switch; see TOUCH_MODES below). 'buttons': a touch presses the on-screen keys,
  // which frontend_ohos.c merges into the pad. 'mouse': a finger on the game area would be the Switch's USB mouse
  // pointer, which this game reads itself; the host side (totk_napi.c / runtime/input.c, a mouse report path) is not
  // written yet, so the mode stays 'buttons' and the setting is not shown.
  static readonly touchMode: string = 'buttons';
}

// The touch modes this port will offer, as a setting (设置 触屏输入) once 'mouse' exists on the host. The shell has no
// setting for it yet: TOUCH_MODES is here so the page and the runtime can name the two modes without a second list.
export const TOUCH_MODES: string[] = ['buttons', 'mouse'];

// The on-screen keys: Switch button bits (nn::hid), centre as fractions of the game area, size factor, ring colour,
// pill width (PhoneControls.ets; KeySpec.ets). The runtime ORs the bits of every finger held (frontend_ohos.c
// touch_merge_locked), so one key may hold two buttons.
// Full pad, including the D-pad shortcuts and both stick clicks. Leave
// the bottom centre open for swiping and the optional second stick.
export const ACTION_KEYS: KeySpec[] = [
  new KeySpec('ZL', '', 256, 0.10, 0.105, 0.95, '#8A94A6'),
  new KeySpec('L', '', 64, 0.22, 0.105, 0.90, '#8A94A6'),
  new KeySpec('ZR', '', 512, 0.90, 0.182, 0.90, '#8A94A6'),
  new KeySpec('R', '', 128, 0.77, 0.182, 0.90, '#8A94A6'),
  new KeySpec('上', 'dpad_up', 8192, 0.32, 0.31, 0.85),
  new KeySpec('左', 'dpad_left', 4096, 0.24, 0.42, 0.85),
  new KeySpec('右', 'dpad_right', 16384, 0.40, 0.42, 0.85),
  new KeySpec('下', 'dpad_down', 32768, 0.32, 0.53, 0.85),
  new KeySpec('L3', '', 16, 0.32, 0.85, 0.80),
  new KeySpec('R3', '', 32, 0.77, 0.85, 0.80),
  new KeySpec('X', '', 4, 0.835, 0.345, 1, '#5B8CFF'),
  new KeySpec('Y', '', 8, 0.74, 0.485, 1, '#35D07F'),
  new KeySpec('A', '', 1, 0.93, 0.485, 1, '#FF5D6C'),
  new KeySpec('B', '', 2, 0.835, 0.625, 1, '#FFC53D'),
  new KeySpec('−', '', 2048, 0.42, 0.085, 0.75, '', 1.12),
  new KeySpec('+', '', 1024, 0.58, 0.085, 0.75, '', 1.12),
];

// Keep the handheld clock. The 1.9.0 frame patches do not match 1.8.2.
export const HIDDEN_SETTINGS: string[] = ['console_mode', 'frame_gen', 'render_res', 'aspect', 'gyro',
  'far_clamp', 'shadow_cascades', 'point_shadows', 'shadows'];

// This game's own version of a shell option (same key and group: its title, default, choices and note).
export const SETTING_OVERRIDES: SettingOption[] = [
  new SettingOption('fps_cap', '性能', '游戏帧率', '60', [new Choice('60', '60')],
    '显示时钟固定为 60 Hz，1.8.2 使用游戏原有的帧率控制。'),
  new SettingOption('touch_layout', '操作', '触屏按键布局', 'custom',
    [new Choice('custom', GameProfile.layoutName), new Choice('standard', '标准手柄')],
    '左摇杆移动，滑动屏幕转动视角。方向键、L3 和 R3 均可直接点击。可在游戏菜单切换为标准手柄布局。'),
];

// The preset cards: only options this game uses, each preset with its own keys (输出分辨率 only in 流畅, the one preset
// without an upscaler, the only case it counts). 均衡 is the defaults, so a first start shows it lit. Not measured on
// this game yet: TODO after the first run on the phone.
export const GAME_PRESETS: Preset[] = [
  new Preset('流畅', '不超分 · 输出 1920 · 游戏自带抗锯齿', ['upscaler', 'output_res', 'aa', 'bc_etc'],
    ['off', '1920', 'fxaa', 'fast']),
  new Preset('均衡', 'SGSR 超分 · 游戏自带抗锯齿', ['upscaler', 'aa', 'bc_etc'], ['sgsr', 'fxaa', 'fast']),
  new Preset('画质', 'FSR 超分 · 叠加 SMAA · 高质量 ETC2', ['upscaler', 'aa', 'bc_etc'], ['fsr', 'smaa', 'quality']),
];

// Shown while the game loads, one at a time.
export const TIPS: string[] = [
  '游戏中点屏幕顶部中间的小标签（或用返回手势）打开游戏菜单：返回游戏、设置、触屏按键、按键布局',
  '触屏按键就是 Switch 手柄的键位：左摇杆移动，右摇杆转视角，A 跳跃，B 翻滚近战，X 攻击，Y 举盾',
  'ZL 瞄准 / 对话，ZR 射箭 / 释放武器能力，L 锁定敌人，+ 打开游戏菜单，− 地图',
  '打开游戏菜单不会暂停游戏：先按 + 打开游戏自己的菜单，再开这个菜单',
  '连接手柄后触屏按键会自动隐藏；在游戏菜单里可以强制显示',
  '每次开始游戏前都会自动备份存档，在“存档”页可以恢复',
  '“设置”里的预设可以一键切换流畅、均衡、画质',
  '旷野之息的大世界streaming压力与王国之泪同级，帧率以实测为准',
];
