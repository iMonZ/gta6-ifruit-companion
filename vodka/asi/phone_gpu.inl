// SPDX-License-Identifier: GPL-3.0-or-later
// Included in gpu.cpp's anonymous namespace. All GPU slot mutations use
// guard. No VISE/native calls, queue waits or device flushes on this path.
namespace direct {
using namespace phone_surface;
constexpr GUID phoneTag = {0xde3fe843, 0x16d4, 0x4be2, {0x82,0x3d,0x4f,0x2a,0xb9,0xe3,0xdb,0x40}};
std::atomic<uint64_t> owner{}, ready{}, lastDraw{};
struct Transfer {
    ComPtr<Resource> buffer, candidate;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D12Device> device;
    ID3D12CommandList *pending{};
    bool staging{};
    uint8_t *mapped{};
    uint64_t serial{}, generation{}, revision{};
    bool available() const {
        if (pending || staging) return false;
        if (!fence) return true;
        auto done = fence->GetCompletedValue();
        return done != UINT64_MAX && done >= serial;
    }
    bool allocate(Resource *target, bool readback) {
        ComPtr<ID3D12Device> dev;
        if (FAILED(target->GetDevice(IID_PPV_ARGS(&dev)))) return false;
        if (device.Get() == dev.Get()) return true;
        *this = {};
        D3D12_HEAP_PROPERTIES heap{};
        heap.Type = readback ? D3D12_HEAP_TYPE_READBACK : D3D12_HEAP_TYPE_UPLOAD;
        D3D12_RESOURCE_DESC desc{};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        desc.Width = readback ? pitch : pitch * height;
        desc.Height = desc.DepthOrArraySize = desc.MipLevels = desc.SampleDesc.Count = 1;
        desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        if (FAILED(dev->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc,
                readback ? D3D12_RESOURCE_STATE_COPY_DEST : D3D12_RESOURCE_STATE_GENERIC_READ,
                nullptr, IID_PPV_ARGS(&buffer))) ||
            FAILED(dev->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)))) return false;
        if (!readback) {
            // Upload heaps stay mapped for the resource lifetime. Only
            // prepare() writes, after available() has checked the fence.
            D3D12_RANGE empty{};
            void *data = nullptr;
            if (FAILED(buffer->Map(0, &empty, &data))) return false;
            mapped = static_cast<uint8_t *>(data);
        }
        device = dev;
        return true;
    }
    void recorded(List *list) {
        pending = list;
        ++pendingCount;
    }
    void signal(Queue *q, UINT n, ID3D12CommandList *const *lists) {
        if (!pending || std::find(lists, lists + n, pending) == lists + n) return;
        if (FAILED(q->Signal(fence.Get(), ++serial))) {
            serial = UINT64_MAX; // Quarantine this buffer.
            report("Android texture fence failed");
        }
        pending = nullptr;
        --pendingCount;
    }
};
Transfer probe, uploads[4];
unsigned preferred{};
uint64_t probing{};
unsigned attempts{};
static bool upload(void *ctx, const uint8_t *rgba, size_t len) {
    if (!rgba || len != 512 * 1024 * 4) return false;
    fill(static_cast<uint8_t *>(ctx), rgba);
    return true;
}

// Decoder notification on a worker. Only use already mapped, fence-complete
// storage. The reservation prevents recording, reallocation or submission
// while the worker writes. No GPU or bridge call holds the other side's lock.
void stageLatest(uint64_t id) {
    std::unique_lock lock(guard, std::try_to_lock);
    if (!lock || !id || owner.load() != id || ready.load() != id) return;
    for (unsigned offset = 0; offset < std::size(uploads); ++offset) {
        auto index = (preferred + offset) % std::size(uploads);
        auto &slot = uploads[index];
        if (!phone_surface::stage(lock, slot, id,
                [] { return owner.load(); },
                [&](uint64_t rev) {
                    auto next = android_frame(id, rev, slot.mapped, upload);
                    MemoryBarrier(); // Publish mapped writes before another thread submits.
                    return next;
                }))
            continue;
        if (slot.revision) preferred = static_cast<unsigned>(index);
        break;
    }
}

// Called under guard *before* ExecuteCommandLists. The slot was reserved
// only after its previous fence completed. No writes after submission.
void prepare(UINT n, ID3D12CommandList *const *lists) {
    for (auto &slot : uploads) {
        if (!slot.pending || std::find(lists, lists + n, slot.pending) == lists + n) continue;
        auto previous = slot.revision;
        slot.revision = latch(slot.mapped, slot.generation, previous,
            [] { return owner.load(); },
            [&](uint64_t rev) { return android_frame(slot.generation, rev, slot.mapped, upload); });
        if (slot.revision) {
            preferred = static_cast<unsigned>(&slot - uploads);
            lastDraw = GetTickCount64();
            if (ready.exchange(slot.generation) != slot.generation)
                report("Android direct D3D12 presentation active");
        }
    }
}
void present(List *list, Resource *target, const Barrier *barrier, DXGI_FORMAT format) {
    const auto id = owner.load();
    if (!id || !rgba(format)) return;
    std::unique_lock lock(guard, std::try_to_lock);
    if (!lock || owner.load() != id) return;

    D3D12_TEXTURE_COPY_LOCATION texture{}, buffer{};
    texture.pResource = target;
    texture.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
    buffer.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
    if (probing != id) {
        probing = id;
        attempts = 0;
    }
    if (probe.candidate && probe.available()) {
        void *row = nullptr;
        if (probe.generation == id && SUCCEEDED(probe.buffer->Map(0, nullptr, &row))) {
            const bool verified = matches(static_cast<const uint8_t *>(row));
            D3D12_RANGE empty{};
            probe.buffer->Unmap(0, &empty);
            if (verified && SUCCEEDED(probe.candidate->SetPrivateData(phoneTag, sizeof id, &id))) {
                attempts = 8;
                report("Android private texture verified");
            }
        }
        probe.candidate.Reset();
    }
    uint64_t tag{};
    UINT size = sizeof tag;
    if (FAILED(target->GetPrivateData(phoneTag, &size, &tag)) || size != sizeof tag || tag != id) {
        if (attempts >= 8 || !probe.available() || !probe.allocate(target, true)) return;
        ++attempts;
        buffer.pResource = probe.buffer.Get();
        buffer.PlacedFootprint.Footprint = {format, width, 1, 1, pitch};
        D3D12_BOX row{0, probeRow, 0, width, probeRow + 1, 1};
        transition(list, target, false, barrier, D3D12_RESOURCE_STATE_RENDER_TARGET);
        list->CopyTextureRegion(&buffer, 0, 0, 0, &texture, &row);
        transition(list, target, true, barrier, D3D12_RESOURCE_STATE_RENDER_TARGET);
        probe.candidate = target;
        probe.generation = id;
        probe.recorded(list);
        return;
    }

    // Reuse the last revision when its fence has completed. During
    // repeats this can skip a 2 MiB CPU write even if an older slot is free.
    for (unsigned offset = 0; offset < std::size(uploads); ++offset) {
        auto &slot = uploads[(preferred + offset) % std::size(uploads)];
        if (!slot.available() || !slot.allocate(target, false)) continue;
        if (slot.generation != id) slot.revision = 0;
        slot.generation = id;
        buffer.pResource = slot.buffer.Get();
        buffer.PlacedFootprint.Footprint = {format, width, height, 1, pitch};
        transition(list, target, false, barrier, D3D12_RESOURCE_STATE_RENDER_TARGET, true);
        list->CopyTextureRegion(&texture, 0, 0, 0, &buffer, nullptr);
        transition(list, target, true, barrier, D3D12_RESOURCE_STATE_RENDER_TARGET, true);
        slot.recorded(list);
        return;
    }
}
} // namespace direct
