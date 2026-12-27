#include "FlightGameMode.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RenderingThread.h"
#include "RHI.h"
#include "RHIGlobals.h"

#if PLATFORM_WINDOWS
#include "Windows/AllowWindowsPlatformTypes.h"
#include <d3d11_4.h>
#include "Windows/HideWindowsPlatformTypes.h"
#endif

/*
 * At the start of every frame the renderer reads a small buffer that the graphics card wrote (GPUMessage::FScope: messages
 * of the light grid and the virtual shadow maps, also on Niedrig, where nobody sends any). Unreal treats DirectX 11 as not
 * thread safe and therefore stops the RHI thread for it, which first has to finish the whole previous frame: 2 to 4 ms of
 * 11 to 16 ms per frame on Niedrig (Insights trace of 2026-12-27, RHIThreadLock_Wait).
 * Reading a staging buffer needs only Map and Unmap of the immediate context. Direct3D can protect that context itself
 * (ID3D11Multithread); with the protection on, Unreal may be told that the wait is not necessary. The flag is used for
 * nothing but reading and releasing staging buffers and textures (RHICommandList.cpp, UE 5.9: check again after an update).
 * -nofastreadback leaves everything as Unreal does it.
 */
void FFlightGraphics::UnblockReadbacks()
{
#if PLATFORM_WINDOWS
	if (RHIGetInterfaceType() != ERHIInterfaceType::D3D11 || GRHISupportsMultithreading || FParse::Param(FCommandLine::Get(), TEXT("nofastreadback"))) return;
	ENQUEUE_RENDER_COMMAND(FlightUnblockReadbacks)([](FRHICommandListImmediate& RHICmdList)
	{
		RHICmdList.ImmediateFlush(EImmediateFlushType::FlushRHIThread);
		ID3D11Device* Device = static_cast<ID3D11Device*>(GDynamicRHI->RHIGetNativeDevice());
		if (!Device || (Device->GetCreationFlags() & D3D11_CREATE_DEVICE_SINGLETHREADED)) return;
		ID3D11DeviceContext* Context = nullptr;
		Device->GetImmediateContext(&Context);
		ID3D11Multithread* Protection = nullptr;
		if (Context && SUCCEEDED(Context->QueryInterface(__uuidof(ID3D11Multithread), reinterpret_cast<void**>(&Protection))))
		{
			Protection->SetMultithreadProtected(1);
			GRHISupportsMultithreading = Protection->GetMultithreadProtected() != 0;
			Protection->Release();
		}
		if (Context) Context->Release();
		UE_LOG(LogTemp, Display, TEXT("DirectX 11: reading buffers without stopping the RHI thread: %d"), GRHISupportsMultithreading ? 1 : 0);
	});
#endif
}
