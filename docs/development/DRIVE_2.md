# 旋回と速度制限を試験する

[担当の目次](DRIVE_GUIDE.md) · [共通の編集・提出手順](../setup/TEAM_WORKFLOW.md)

**環境** 軽量構成で実行できます。使用する幅と上限は試験用です。

[drive_smoke.cpp](../../cansat/development/tests/drive_smoke.cpp) で `inputs.now.ns +=` を検索し、その直前に以下を追加します。直進と欠損の検査は残します。既存の [DriveScaffold::update](../../cansat/development/src/DriveScaffold.cpp) が速度上限を検査してから左右速度を計算します。

```cpp
    auto turn = command;
    turn.angular_radps = 0.5;
    inputs.command = turn;
    const auto turning = controller.update(inputs, 0.05f);
    if (!turning.target_mps || (*turning.target_mps)[0] != 0.125
        || (*turning.target_mps)[1] != 0.375 || turning.motor_pwm) return 1;

    turn.linear_mps = 1.25;
    inputs.command = turn;
    const auto rejected = controller.update(inputs, 0.05f);
    if (rejected.diagnostic != ino::Error::InvalidCommand
        || drives(rejected.target_mps) || drives(rejected.simulated_twist)
        || rejected.motor_pwm) return 1;
    inputs.command = command;
```

保存し、Test Labホームの「担当コードをビルド・試験」→「Drive」→「ビルドしてPC試験を実行」を押します。失敗した場合はログの担当テスト名と最初のエラーを確認します。。さらに既存の `expired` の直後に `expired.diagnostic == ino::Error::StaleCommand` を検査する条件を加え、期限と速度上限が別の理由で拒否されることを確認します。

**完了条件** 左0.125・右0.375 m/s、1.25 m/sの指令は `InvalidCommand`、期限ちょうどは `StaleCommand`。拒否時に駆動出力がありません。

**次へ** [停止・計測・基板試験](DRIVE_3.md)。
