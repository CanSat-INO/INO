# 共通定義

`ino/types.hpp` はSDK v1の論理型、`ino/math.hpp` は座標・時刻の基礎関数、`ino/safety.hpp` はDriveの受信・出力ゲート。C++17を使いROS、Arduino、FreeRTOSへの依存はない。共通型のメモリ配置を通信形式に使用しない。

既存の /bench JSON v1 に仮想Driveのboot ID、セッション開始と発行の単調時刻を追加した。旧Exampleはこれらを読み飛ばす。常駐Adapterは同一Linuxホスト上のbenchプロセスとの単調時計共有、ROS発行元1つ、および受信側起動/リセット以降に発行された指令を前提とする。受信側boot IDはローカルのゲートに渡す。認証や分散時計同期の契約は実機移行時に別途設計する。

物理CANのID/DLC/ビットレート/量子化/バイト順、TWELITEのモードとペイロード、Wi-Fiの転送方式と保存ACK、およびNVSはTBD。仕様確定後に各インターフェースで版、互換性、golden vectorをレビューする。仮想JSONと内部IPCは仮想ベンチ専用。
