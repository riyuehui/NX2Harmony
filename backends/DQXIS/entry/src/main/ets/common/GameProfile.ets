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
  static readonly title: string = '勇者斗恶龙XI S';
  static readonly short: string = '勇者斗恶龙XI S';
  static readonly version: string = '1.0.4';                            // v262144 (assets/expected-dqxis-v262144.json)
  static readonly accent: string = '#2B5BD7';                           // the blue of the title screen / logo
  static readonly accent2: string = '#E8C36A';                          // the series' gold
  static readonly dataDir: string = 'game-dqxis';                       // files/<dataDir>/romfs.bin
  static readonly seed: string = 'android/shaders/dqxis262144/seed.vkpack';   // the Vulkan shader seed under files/
  // The RomFS image holds the game's data as legacy v4 Unreal Engine 4 paks (pakchunk0/1-Switch.pak, LZ5-compressed;
  // the update adds *_0_P.pak); the runtime verifies the image on the first start after a push (runtime/romfs.c), so no
  // size is promised here (prepared/dqxis/romfs is not packed yet).
  static readonly firstBoot: string = '第一次启动会校验游戏数据，之后启动会快很多。';
  // Saves (components/Saves): each slot's progress file under the save root, as a pattern whose one group is the
  // slot number (no group: the game keeps one save at the root; '': not known yet, the save root counts as one save
  // when it has files). DRAGON QUEST XI S has not saved on the phone yet; the slot file names go in once they are read.
  static readonly saveSlot: string = '';
  static readonly saveMarkers: string[] = [];
  static readonly saveExample: string = '';
  static readonly saveZip: string = 'DQXIS saves';
  // The on-screen controls (components/Controls): the sticks' captions (left, right), whether the free screen right of
  // the keys is a swipe camera (the right stick by distance; this is a 3D RPG with a free camera, so yes), the name of
  // the game's own key layout (设置 触屏按键布局, the game menu).
  static readonly stickLabels: string[] = ['移动', '视角'];
  static readonly swipeLook: boolean = true;
  static readonly layoutName: string = '勇者斗恶龙XI S';
  // The scene the page reports to the system's game service (pages/Game.ets reportGameScene) beside the runtime's own
  // report (native-harmonyos/ohos/totk_napi.c gameperf_thread, ohos/ohos_gameperf.c); the system keeps whichever lands
  // last, so the two must agree. 60: the port's target (nxnative game.tsv fps_target 60; the rewriter writes Unreal's
  // t.MaxFPS / nvn.SyncInterval by name). Not measured on the phone yet: the Switch handheld rate is 30, so the honest
  // number goes in after the first run. The key threads are the runtime's starting pair (the same for every game here).
  static readonly sceneFps: number = 60;
  static readonly sceneKeyThread: string = 'render|totk-walk|logic|totk-walk';
  // The touch input mode (a reserved switch; see TOUCH_MODES below). 'buttons': a touch presses the on-screen keys,
  // which frontend_ohos.c merges into the pad. 'mouse': not this game's input, so the mode stays 'buttons'.
  static readonly touchMode: string = 'buttons';
}

// The touch modes this port will offer, as a setting (设置 触屏输入) once 'mouse' exists on the host. The shell has no
// setting for it yet: TOUCH_MODES is here so the page and the runtime can name the two modes without a second list.
export const TOUCH_MODES: string[] = ['buttons', 'mouse'];

// The on-screen keys: Switch button bits (nn::hid), centre as fractions of the game area, size factor, ring colour,
// pill width (PhoneControls.ets; KeySpec.ets). The runtime ORs the bits of every finger held (frontend_ohos.c
// touch_merge_locked), so one key may hold two buttons.
// DRAGON QUEST XI S, a 3D RPG: left stick moves, right stick (or a swipe on the free screen) turns the camera, A
// confirms / talks, B cancels / dashes, X opens the menu, Y attacks, L / R / ZL / ZR are the shoulder shortcuts and
// + / − the menu / map pages. The exact in-game mapping is checked on the phone; the placement below is the UO shell's
// verified one (no two keys overlap on the smallest 731x338 vp area, A and R keep 28 vp from the right edge for the
// system's side-swipe back gesture), kept until the first device run says otherwise. The D-pad stays for the menus.
export const ACTION_KEYS: KeySpec[] = [
  new KeySpec('ZL', '', 256, 0.76, 0.80, 0.9, '#8A94A6'),
  new KeySpec('L', '', 64, 0.76, 0.66, 0.9, '#8A94A6'),
  new KeySpec('上', 'dpad_up', 8192, 0.13, 0.15, 0.9),
  new KeySpec('左', 'dpad_left', 4096, 0.115, 0.29, 0.9),
  new KeySpec('右', 'dpad_right', 16384, 0.215, 0.29, 0.9),
  new KeySpec('下', 'dpad_down', 32768, 0.13, 0.425, 0.9),
  new KeySpec('X', '', 4, 0.845, 0.36, 1, '#5B8CFF'),
  new KeySpec('Y', '', 8, 0.76, 0.52, 1, '#35D07F'),
  new KeySpec('A', '', 1, 0.93, 0.52, 1, '#FF5D6C'),
  new KeySpec('B', '', 2, 0.845, 0.68, 1, '#FFC53D'),
  new KeySpec('ZR', '', 512, 0.845, 0.12, 1, '#8A94A6'),
  new KeySpec('R', '', 128, 0.93, 0.12, 1, '#8A94A6'),
  new KeySpec('减号 −', 'minus', 2048, 0.40, 0.085, 0.75, '', 1.12),
  new KeySpec('加号 +', 'plus', 1024, 0.60, 0.085, 0.75, '', 1.12),
];

// Settings (components/Settings/SettingsModel.ets) this game has no use for: not shown, not compared by the presets
// and left out of env.txt, so the runtime's defaults hold (native-harmonyos/ohos/totk_napi.c). For DRAGON QUEST XI S:
// 渲染分辨率 和 画面比例 are Tears of the Kingdom's patches (this game's game-patch file, overlay/runtime/game_patches_dqxis.c,
// starts empty; Unreal keeps its own output and render sizes), 主机模式 stays handheld, 鸿蒙超级插帧 has no reader, and the
// four 1.4.3 renderer reductions are read by Tears of the Kingdom's patches only. 体感: the game has no motion controls,
// so the sensors stay off. 划屏视角速度 stays: this game has a camera the swipe drives.
export const HIDDEN_SETTINGS: string[] = ['console_mode', 'frame_gen', 'render_res', 'aspect', 'gyro',
  'far_clamp', 'shadow_cascades', 'point_shadows', 'shadows'];

// This game's own version of a shell option (same key and group: its title, default, choices and note).
// 游戏帧率 (fps_cap): the game paces itself (Unreal's t.MaxFPS / nvn.SyncInterval, written by the rewriter), so the
// runtime only reads the rate as the guest vsync's clock (totk_napi.c: 60 when env.txt says nothing; this option writes
// 60). 超分辨率: the shell's own upscalers run on the game's output frame for every game here (overlay vk_post.c), and
// 输出分辨率 counts only with 超分辨率 关. 抗锯齿: SMAA likewise runs on the game's output frame (TOTK_FXAA has no reader
// here, so 关 and the game's own anti-aliasing are the same). 触屏按键布局: this layout is the game's own placement of the
// Switch's buttons; 标准手柄 is the shell's Switch pad (the same buttons plus L3 / R3).
export const SETTING_OVERRIDES: SettingOption[] = [
  new SettingOption('fps_cap', '性能', '游戏帧率', '60', [new Choice('60', '60')],
    '固定 60：画面按 60 Hz 输出，游戏自己的节奏（帧率由改写器写 Unreal 的 t.MaxFPS，不调游戏速度）'),
  new SettingOption('touch_layout', '操作', '触屏按键布局', 'custom',
    [new Choice('custom', GameProfile.layoutName), new Choice('standard', '标准手柄')],
    '勇者斗恶龙XI S：十字键 + A B X Y + L R + ZL ZR + + −，左右手分开摆放；标准手柄：Switch 原样的按键位置（还多出 L3 / R3，游戏菜单里也能切换）'),
];

// The preset cards: only options this game uses, each preset with its own keys (输出分辨率 only in 流畅, the one preset
// without an upscaler, the only case it counts). 均衡 is the defaults, so a first start shows it lit. Not measured on
// this game yet: TODO after the first run on the phone. No bc_etc here: this game's texture formats are not checked yet
// (the BC -> ETC2 pack is SW5's / UO's step).
export const GAME_PRESETS: Preset[] = [
  new Preset('流畅', '不超分 · 输出 1920 · 游戏自带抗锯齿', ['upscaler', 'output_res', 'aa'],
    ['off', '1920', 'fxaa']),
  new Preset('均衡', 'SGSR 超分 · 游戏自带抗锯齿', ['upscaler', 'aa'], ['sgsr', 'fxaa']),
  new Preset('画质', 'FSR 超分 · 叠加 SMAA', ['upscaler', 'aa'], ['fsr', 'smaa']),
];

// Shown while the game loads, one at a time.
export const TIPS: string[] = [
  '游戏中点屏幕顶部中间的小标签（或用返回手势）打开游戏菜单：返回游戏、设置、触屏按键、按键布局',
  '左半屏摇杆移动，右半屏空白处划动转视角；A 确认 / 对话，B 取消 / 冲刺，X 打开菜单',
  '打开游戏菜单不会暂停游戏：先按 + 打开游戏自己的菜单，再开这个菜单',
  '连接手柄后触屏按键会自动隐藏；在游戏菜单里可以强制显示',
  '每次开始游戏前都会自动备份存档，在“存档”页可以恢复',
  '“设置”里的预设可以一键切换流畅、均衡、画质',
  '触屏按键布局可以在“设置”里换成标准手柄（Switch 原样的位置，还多出 L3 / R3）',
];