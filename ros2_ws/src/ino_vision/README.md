# INØ Vision 開発ガイド

`ino_vision` は画像処理担当の独立したROS 2パッケージです。`ino_camera_sim` のGazeboカメラと平行化処理、ROSの `stereo_image_proc` を再利用します。Main、Drive、Cameraのファームウェアや実機は必要ありません。担当者はこのパッケージ内でノード・設定を追加し、出力は `/vision` を起点に確認できます。

## ビルド

Ubuntu 26.04のROS 2 Lyricalに、リポジトリの[ROS/Gazebo環境](../../../docs/setup/README.md)を導入します。下記はリポジトリ直下から実行します。

```bash
sudo apt install ros-lyrical-stereo-image-proc
source /opt/ros/lyrical/setup.bash
cd ros2_ws
colcon build --packages-select ino_camera_sim ino_vision
cd ..
source ros2_ws/install/setup.bash
```

## Gazeboを使う

1. 端末Aでカメラシミュレーターを起動します。カメラ固定の確認なら手動走行は不要です。

   ```bash
   export ROS_DOMAIN_ID=64
   bash ros2_ws/src/ino_camera_sim/scripts/start.sh gui:=true slam:=false rviz:=false
   ```

2. 端末Bで同じドメインと用意したROS環境を使い、平行化済みのストリームに接続します。

   ```bash
   source ros2_ws/install/setup.bash
   export ROS_DOMAIN_ID=64
   source scripts/sim-environment.sh
   ino_sim_wait
   ros2 launch ino_vision stereo.launch.py rviz:=true
   ```

3. 端末Cでも端末Bと同じ `source` とドメイン設定を行い、`ros2 run ino_vision check_stereo.py` を実行します。同じ取得時刻の視差と点群を受け取ると、フレーム、ベースライン、有限の点数、中央値の奥行きを表示します。RVizの「Stereo points」で同じ点群を確認できます。

## Gazeboなしで再現する

録画する場合は端末Aの実行中に、同じドメインの別端末から `bash scripts/sensor-bag.sh record /tmp/ino-vision-bag` を実行します。終了はCtrl+Cを押し、`ros2 bag info /tmp/ino-vision-bag` で `/clock`、`/tf_static` と左右の画像・CameraInfoを確認します。カメラ実行フォルダーの `effective.yaml` も同じセットとして保持します。画像と較正の組合せで点群が変わるためです。

再生時にはライブと分離したドメイン76を使用します。端末Aで `bash scripts/sensor-bag.sh play /tmp/ino-vision-bag` を実行すると、許可されたセンサー関連Topicだけが一時停止状態で準備されます。端末Bで以下を実行します。

```bash
source ros2_ws/install/setup.bash
export ROS_DOMAIN_ID=76
source scripts/sim-environment.sh
ino_sim_wait
ros2 launch ino_vision stereo.launch.py source:=raw calibration:=/path/to/effective.yaml rviz:=true
```

端末Cでも同じROS環境とドメインを設定してから、`ros2 service call /rosbag2_player/resume rosbag2_interfaces/srv/Resume '{}'` を実行します。短いbagでは再開前に別端末で `ros2 run ino_vision check_stereo.py` を待機させると結果を確認しやすくなります。再生が終了したら起動した各端末でCtrl+Cを押します。

## Topic・時刻・座標系

| Topic | 型 | 用途 |
|---|---|---|
| `/raw/{left,right}/image` | `sensor_msgs/msg/Image` | Gazeboまたはbagの元画像 |
| `/raw/{left,right}/camera_info` | `sensor_msgs/msg/CameraInfo` | カメラの内部パラメーター |
| `/stereo/{left,right}/image` と `camera_info` | ImageとCameraInfo | ライブで再利用する平行化済み入力。rawモードでは `/vision/rectified/{left,right}/...` |
| `/clock` | `rosgraph_msgs/msg/Clock` | Gazeboまたは再生のシミュレーション時刻 |
| `/tf`, `/tf_static` | `tf2_msgs/msg/TFMessage` | フレーム間の変換。固定カメラの光学フレームは主に `/tf_static` |
| `/vision/disparity` | `stereo_msgs/msg/DisparityImage` | 視差、焦点距離、ベースライン |
| `/vision/points2` | `sensor_msgs/msg/PointCloud2` | `left_optical` フレームの点群 |

視差ノードは左右の画像とCameraInfoを **同じheader.stamp** で同期します。逐次撮影の `/capture` Topicはここでは使用しません。処理ノードとRVizは `use_sim_time=true` を使用します。画素の取得時刻とbagの受信時刻は別です。光学座標の正方向は右・下・前、RVizの既定Fixed Frameは `base_link` です。bagに変換が不足する場合は `left_optical` を選ぶとカメラ基準で確認できます。

既存raw平行化ノードはReliable／Volatile（深さ10）で受信するため、録画再生は `scripts/sensor-replay-qos.yaml` のReliable上書きを使います。確認ノードとRVizは視差・点群の購読にBest Effort／Volatileを使用します。`/tf_static` はReliable／Transient Localです。受信が止まったら `ros2 topic info /raw/left/image -v` で発行元・購読・QoSを、`ros2 topic echo /clock --once` で時計を確認します。Lyricalの端末はすべて同じROS_DOMAIN_IDと `rmw_zenoh_cpp` を使います。

## 既存実装との比較

既定のBMとSGBMは両方ともROSの `stereo_image_proc` 実装です。較正・解像度・取得時刻を固定し、BMを基準としてSGBMや担当ノードの点数・奥行き・処理時間を比較します。例として録画再生時の平行化済み入力を共有して、別端末で次を起動できます。

```bash
ros2 launch ino_vision stereo.launch.py source:=rectified input_namespace:=/vision/rectified output_namespace:=/vision_sgbm algorithm:=sgbm
ros2 run ino_vision check_stereo.py --namespace /vision --namespace /vision_sgbm
```

両方の名前空間を指定すると、同一の `stamp` とフレームの結果を出力します。点数だけで姿勢推定や測距精度の合格とは判断できません。Gazeboの可視化・RTAB-Map・Stop&Goの比較は[既存カメラ試験](../../../tools/module_test_lab/README_CAMERA_SIM_JA.md)を利用します。[ROS stereo_image_procの説明](https://index.ros.org/p/stereo_image_proc/)
