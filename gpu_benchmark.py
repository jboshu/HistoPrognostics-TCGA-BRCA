"""GPU throughput benchmark for DenseNet121 on AMD 7900 XTX"""
import torch
import time
import torchvision

print(f"PyTorch: {torch.__version__}")
print(f"HIP: {torch.version.hip}")
print(f"GPU: {torch.cuda.get_device_name(0)}")
free, total = torch.cuda.mem_get_info()
print(f"VRAM: {(total-free)/1024**3:.2f}/{total/1024**3:.1f} GB")
print()

# GPU benchmark
model = torchvision.models.densenet121(weights="DEFAULT").cuda().eval()
print("=== GPU Throughput (DenseNet121, 224x224) ===")
for bs in [4, 16, 32, 64, 128, 256]:
    x = torch.randn(bs, 3, 224, 224, device="cuda")
    # warmup
    with torch.no_grad():
        _ = model(x)
    torch.cuda.synchronize()

    n_iter = 20
    t0 = time.time()
    with torch.no_grad():
        for _ in range(n_iter):
            _ = model(x)
    torch.cuda.synchronize()
    elapsed = time.time() - t0
    tiles_sec = bs * n_iter / elapsed
    ms_batch = elapsed / n_iter * 1000
    print(f"  batch={bs:3d}: {tiles_sec:7.0f} tiles/sec | {ms_batch:.1f} ms/batch")

print()

# CPU benchmark
model_cpu = torchvision.models.densenet121(weights="DEFAULT").cpu().eval()
print("=== CPU Throughput ===")
for bs in [4, 16]:
    x = torch.randn(bs, 3, 224, 224)
    with torch.no_grad():
        _ = model_cpu(x)
    n_iter = 10
    t0 = time.time()
    with torch.no_grad():
        for _ in range(n_iter):
            _ = model_cpu(x)
    elapsed = time.time() - t0
    tiles_sec = bs * n_iter / elapsed
    ms_batch = elapsed / n_iter * 1000
    print(f"  batch={bs:3d}: {tiles_sec:7.0f} tiles/sec | {ms_batch:.1f} ms/batch")

print()

# Resize benchmark
print("=== Resize 512->224 Benchmark (batch=16) ===")
x512 = torch.randn(16, 3, 512, 512)
resize_t = torchvision.transforms.Resize((224, 224))

# Method 1: per-image loop (original code)
t0 = time.time()
for _ in range(20):
    _ = torch.stack([resize_t(x512[i]) for i in range(16)])
t_loop = time.time() - t0
print(f"  Per-image loop: {t_loop/20*1000:.1f} ms/batch")

# Method 2: F.interpolate (vectorized)
t0 = time.time()
for _ in range(20):
    _ = torch.nn.functional.interpolate(x512, size=224, mode="bilinear", align_corners=False)
t_interp = time.time() - t0
print(f"  F.interpolate:  {t_interp/20*1000:.1f} ms/batch")

# Method 3: F.interpolate on GPU
x512_gpu = x512.cuda()
t0 = time.time()
for _ in range(20):
    _ = torch.nn.functional.interpolate(x512_gpu, size=224, mode="bilinear", align_corners=False)
torch.cuda.synchronize()
t_gpu = time.time() - t0
print(f"  GPU F.interp:   {t_gpu/20*1000:.1f} ms/batch")

print()
print("=== Full Pipeline (per batch=16) ===")
# Simulate: load numpy -> tensor -> resize -> forward
import numpy as np
dummy = np.random.rand(16, 3, 512, 512).astype(np.float32)

t0 = time.time()
for _ in range(20):
    t = torch.from_numpy(dummy)
    t_r = torch.nn.functional.interpolate(t, size=224, mode="bilinear", align_corners=False)
    t_g = t_r.cuda()
    with torch.no_grad():
        _ = model(t_g)
    torch.cuda.synchronize()
t_full_gpu = time.time() - t0
print(f"  numpy->GPU forward: {t_full_gpu/20*1000:.1f} ms/batch ({16*20/t_full_gpu:.0f} tiles/sec)")

t0 = time.time()
for _ in range(20):
    t = torch.from_numpy(dummy)
    t_r = torch.nn.functional.interpolate(t, size=224, mode="bilinear", align_corners=False)
    with torch.no_grad():
        _ = model_cpu(t_r)
t_full_cpu = time.time() - t0
print(f"  numpy->CPU forward: {t_full_cpu/20*1000:.1f} ms/batch ({16*20/t_full_cpu:.0f} tiles/sec)")

# Estimate total time for 200 patients * 10542 tiles avg
total_tiles = 200 * 10542
print()
print(f"=== ETA for {total_tiles:,} tiles ===")
gpu_rate = 16 * 20 / t_full_gpu
cpu_rate = 16 * 20 / t_full_cpu
print(f"  GPU pipeline: {total_tiles/gpu_rate/60:.0f} min ({total_tiles/gpu_rate/3600:.1f} hours)")
print(f"  CPU pipeline: {total_tiles/cpu_rate/60:.0f} min ({total_tiles/cpu_rate/3600:.1f} hours)")
