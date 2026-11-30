# 竹崎フィールドと Module Test Lab

Ubuntu 26.04 / ROS 2 Lyrical / Gazebo Jetty の Module Test Lab で「竹崎フィールド」タブを開きます。入力欄で、別途生成済みの竹崎データを持つ 3DWeb のルートを指定してください。環境変数 TAKEZAKI_3DWEB でも初期値を指定できます。

必要な生成済みワールドは gazebo-world/outputs/takezaki-manual-v12/ の crane_drop.sdf、manual_drive_rviz.sdf、manual.gui.config、terrain_collision.obj、placement.json と、各 SDF が参照するアセットです。SILは同じ3DWeb内の crane-route-v8/route.json と contest-field-v2/source.json も参照します。生成済みSDFは元のメッシュの絶対パスを含むため、別の場所で使用する場合はメッシュURIをその環境に合わせて生成します。ワールド、写真、テクスチャは各自のローカルデータを使用します。

- 着地点から手動運転。タブで前進・後退・旋回を操作し、RViz2で左右のカメラ映像を確認できます。
- クレーン昇降・遠隔投下。収納位置から約30 mまで上げて投下します。
- INO実コードSIL。試験するホストC++アダプターを明示し、上昇が止まった後に投下します。パラシュートは無風・投下1秒後に開き始める基準条件です。地上では指定したアダプターが返した左右モーター指令を使用します。

停止専用の既存接続コードを使った Lyrical / Jetty 試験では、約29.94 mで投下し、パラシュート全開、芝生への接地、カメラ40フレームの受信まで確認しました。実機判断コードによるコーン到達は未検証です。走行用の仮想GNSSはコーン近傍の地理座標を基準にした近似です。
