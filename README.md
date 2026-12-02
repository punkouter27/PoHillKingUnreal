# PoHillKingUnreal

King of the hill in Unreal Engine 5.8. Eight Unitree R1 robots fight for a mountain summit while the sea rises. Each
one walks with the same shared UNITE brain (MuJoCo 4.1.0 physics, ONNX on the CPU), so the brain that wins here is
the same file that runs in every other Po Unreal app and in PoRobotTrain.

- Product: [docs/PRD.md](docs/PRD.md) · Blueprint: [docs/SPEC.md](docs/SPEC.md) · Plan: [tasks/plan.md](tasks/plan.md)
- First time: `powershell -File Scripts/setup_urlab.ps1`, then build the `PoHillKingUnrealEditor` target (AGENTS.md).
