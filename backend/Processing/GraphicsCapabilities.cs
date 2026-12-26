using System.Runtime.InteropServices;

// Finds out whether the strongest graphics card of this PC can run the flight simulator with
// DirectX 12 (Nanite, Lumen) or should use the lighter DirectX 11 renderer. Asks the driver
// instead of keeping a list of card names.
public class GraphicsCapabilities
{
    private const uint ShaderModel66 = 0x66;
    private const uint SoftwareAdapter = 2;

    public string Name { get; init; } = "no graphics card found";
    public long VideoMemory { get; init; }
    public uint ShaderModel { get; init; }
    public bool MeshShaders { get; init; }

    // Old cards such as the GTX 965M do start with DirectX 12, but far too slowly. Cards with mesh
    // shaders (RTX 20, GTX 16, RX 6000 and newer) manage with 4 GB, older ones only with 6 GB or
    // more (GTX 1060 upwards). Integrated graphics have hardly any memory of their own.
    public bool RecommendsDirectX12 =>
        ShaderModel >= ShaderModel66 && VideoMemory >= (MeshShaders ? 3_500_000_000 : 5_500_000_000);

    public override string ToString() =>
        $"{Name}, {VideoMemory / 1_000_000} MB, shader model {ShaderModel >> 4}.{ShaderModel & 15}, mesh shaders: {(MeshShaders ? "yes" : "no")}";

    public static GraphicsCapabilities Detect()
    {
        try
        {
            return OperatingSystem.IsWindows() ? DetectWindows() : new GraphicsCapabilities();
        }
        catch (Exception)
        {
            // Unknown hardware or no DirectX 12 at all: DirectX 11 is the safe choice.
            return new GraphicsCapabilities();
        }
    }

    private static GraphicsCapabilities DetectWindows()
    {
        var factoryId = new Guid("770aae78-f26f-4dba-a829-253c83d1b387"); // IDXGIFactory1
        Marshal.ThrowExceptionForHR(CreateDXGIFactory1(ref factoryId, out var factory));
        var best = new GraphicsCapabilities();
        try
        {
            var enumAdapters = Method<EnumAdapters1>(factory, 12);
            for (uint i = 0; enumAdapters(factory, i, out var adapter) >= 0; i++)
            {
                try
                {
                    if (Method<GetDesc1>(adapter, 10)(adapter, out var desc) < 0 || (desc.Flags & SoftwareAdapter) != 0)
                        continue;
                    var memory = (long)desc.DedicatedVideoMemory;
                    if (memory < best.VideoMemory)
                        continue;
                    var (shaderModel, meshShaders) = QueryDirect3D12(adapter);
                    best = new GraphicsCapabilities { Name = desc.Description, VideoMemory = memory, ShaderModel = shaderModel, MeshShaders = meshShaders };
                }
                finally
                {
                    Marshal.Release(adapter);
                }
            }
        }
        finally
        {
            Marshal.Release(factory);
        }
        return best;
    }

    private static (uint ShaderModel, bool MeshShaders) QueryDirect3D12(IntPtr adapter)
    {
        var deviceId = new Guid("189819f1-1db6-4b57-be54-1821339b85f7"); // ID3D12Device
        IntPtr device;
        try
        {
            if (D3D12CreateDevice(adapter, 0xc000 /* feature level 12_0 */, ref deviceId, out device) < 0)
                return (0, false);
        }
        catch (DllNotFoundException)
        {
            return (0, false);
        }

        try
        {
            var check = Method<CheckFeatureSupport>(device, 13);

            // Asking for a model newer than the runtime knows is an error, so go down step by step.
            uint shaderModel = 0;
            for (uint wanted = 0x68; wanted >= 0x60 && shaderModel == 0; wanted--)
            {
                var data = new[] { wanted };
                if (check(device, 7 /* D3D12_FEATURE_SHADER_MODEL */, data, 4) >= 0)
                    shaderModel = data[0];
            }

            var options7 = new uint[2]; // MeshShaderTier, SamplerFeedbackTier
            var meshShaders = check(device, 32 /* D3D12_FEATURE_D3D12_OPTIONS7 */, options7, 8) >= 0 && options7[0] != 0;
            return (shaderModel, meshShaders);
        }
        finally
        {
            Marshal.Release(device);
        }
    }

    // COM method by its position in the interface's method table.
    private static T Method<T>(IntPtr instance, int index) where T : Delegate =>
        Marshal.GetDelegateForFunctionPointer<T>(Marshal.ReadIntPtr(Marshal.ReadIntPtr(instance), index * IntPtr.Size));

    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    private delegate int EnumAdapters1(IntPtr self, uint index, out IntPtr adapter);

    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    private delegate int GetDesc1(IntPtr self, out AdapterDesc desc);

    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    private delegate int CheckFeatureSupport(IntPtr self, int feature, [In, Out] uint[] data, uint size);

    [DllImport("dxgi.dll")]
    private static extern int CreateDXGIFactory1(ref Guid id, out IntPtr factory);

    [DllImport("d3d12.dll")]
    private static extern int D3D12CreateDevice(IntPtr adapter, int minimumFeatureLevel, ref Guid id, out IntPtr device);

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct AdapterDesc
    {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)] public string Description;
        public uint VendorId, DeviceId, SubSysId, Revision;
        public UIntPtr DedicatedVideoMemory, DedicatedSystemMemory, SharedSystemMemory;
        public long Luid;
        public uint Flags;
    }
}
