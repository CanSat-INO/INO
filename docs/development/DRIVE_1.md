# 直進後に指令を切る

[担当の目次](DRIVE_GUIDE.md) · [共通の編集・提出手順](../setup/TEAM_WORKFLOW.md)

**環境** 軽量構成で実行できます。Gazeboで機体を見る場合は、ホームの「Gazebo 通し試験」でReference MainとMock Drive/Cameraを選び「実行」を押します。保存済みの `module-events.jsonl` でも走行と停止の順序を追えます。

1. VS Codeで [drive_smoke.cpp](../../cansat/development/tests/drive_smoke.cpp) を開き、検索で `const auto forward = controller.update(inputs, 0.05f);` に移動します。ここでは直進時の左右0.25 m/sとPWMが空であることを検査しています。
2. 直進を検査する `if` の閉じ波括弧の後、`inputs.now.ns +=` の直前に以下を追加します。`reset()` で指令を外し、同じcontrollerで次の周期を実行します。最後の代入で既存の期限境界試験に元の指令を渡します。

```cpp
    inputs.command.reset();
    const auto disconnected = controller.update(inputs, 0.05f);
    if (drives(disconnected.target_mps) || drives(disconnected.simulated_twist)
        || disconnected.motor_pwm) {
        std::cerr << "Drive output remained after command loss\n";
        return 1;
    }
    inputs.command = command;
```

3. 保存し、Test Labホームの「担当コードをビルド・試験」→「Drive」→「ビルドしてPC試験を実行」を押します。失敗した場合はログの担当テスト名と最初のエラーを確認します。

**完了条件** 直進は左右0.25 m/s、欠損後は有効な目標速度・仮想Twist・PWMが残らず、既存の期限切れ検査も通ります。

**次へ** [旋回と制限](DRIVE_2.md)。
