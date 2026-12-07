#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <processthreadsapi.h>
#include <jobapi2.h>
#include <stdio.h>
#include <string>
#include <vector>

static void PrintError(const char* name, BOOL ok, DWORD error) {
    printf("%s.return=%lu\n", name, ok ? 1UL : 0UL);
    printf("%s.last_error=%lu\n", name, ok ? 0UL : error);
}

static std::wstring Quote(const std::wstring& value) {
    std::wstring out = L"\"";
    unsigned int slashes = 0;
    for (wchar_t ch : value) {
        if (ch == L'\\') {
            ++slashes;
        } else if (ch == L'"') {
            out.append(slashes * 2 + 1, L'\\');
            out.push_back(L'"');
            slashes = 0;
        } else {
            out.append(slashes, L'\\');
            slashes = 0;
            out.push_back(ch);
        }
    }
    out.append(slashes * 2, L'\\');
    out.push_back(L'"');
    return out;
}

int wmain() {
    int result = 1;
    HANDLE job = nullptr;
    HANDLE nulHandle = INVALID_HANDLE_VALUE;
    HANDLE process = nullptr;
    HANDLE thread = nullptr;
    LPPROC_THREAD_ATTRIBUTE_LIST attributeList = nullptr;
    std::vector<BYTE> attributeStorage;

    JOBOBJECT_EXTENDED_LIMIT_INFORMATION jobInfo{};
    job = CreateJobObjectW(nullptr, nullptr);
    DWORD error = job ? ERROR_SUCCESS : GetLastError();
    PrintError("CreateJobObjectW", job != nullptr, error);
    if (!job) goto cleanup;

    jobInfo.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    {
        BOOL ok = SetInformationJobObject(
            job, JobObjectExtendedLimitInformation, &jobInfo, sizeof(jobInfo));
        error = ok ? ERROR_SUCCESS : GetLastError();
        PrintError("SetInformationJobObject", ok, error);
        if (!ok) goto cleanup;
    }

    {
        SIZE_T bytes = 0;
        SetLastError(ERROR_SUCCESS);
        BOOL query = InitializeProcThreadAttributeList(nullptr, 1, 0, &bytes);
        error = GetLastError();
        printf("InitializeProcThreadAttributeList.size_query.return=%lu\n", query ? 1UL : 0UL);
        printf("InitializeProcThreadAttributeList.size_query.last_error=%lu\n", error);
        printf("InitializeProcThreadAttributeList.size_query.bytes=%llu\n",
               static_cast<unsigned long long>(bytes));
        if (query || error != ERROR_INSUFFICIENT_BUFFER || bytes == 0) goto cleanup;

        attributeStorage.resize(bytes);
        attributeList = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(attributeStorage.data());
        SetLastError(ERROR_SUCCESS);
        BOOL init = InitializeProcThreadAttributeList(attributeList, 1, 0, &bytes);
        error = init ? ERROR_SUCCESS : GetLastError();
        PrintError("InitializeProcThreadAttributeList.initialize", init, error);
        printf("InitializeProcThreadAttributeList.buffer=%p\n", attributeStorage.data());
        printf("InitializeProcThreadAttributeList.bytes=%llu\n",
               static_cast<unsigned long long>(bytes));
        if (!init) goto cleanup;
    }

    {
        HANDLE jobs[1] = { job };
        SetLastError(ERROR_SUCCESS);
        BOOL ok = UpdateProcThreadAttribute(
            attributeList, 0, PROC_THREAD_ATTRIBUTE_JOB_LIST,
            jobs, sizeof(jobs), nullptr, nullptr);
        error = ok ? ERROR_SUCCESS : GetLastError();
        printf("UpdateProcThreadAttribute.attribute=0x%llx\n",
               static_cast<unsigned long long>(PROC_THREAD_ATTRIBUTE_JOB_LIST));
        printf("UpdateProcThreadAttribute.flags=0\n");
        printf("UpdateProcThreadAttribute.job_handle=%p\n", job);
        printf("UpdateProcThreadAttribute.value_pointer=%p\n", jobs);
        printf("UpdateProcThreadAttribute.value_size=%llu\n",
               static_cast<unsigned long long>(sizeof(jobs)));
        PrintError("UpdateProcThreadAttribute", ok, error);
        if (!ok) goto cleanup;

        STARTUPINFOEXW startup{};
        startup.StartupInfo.cb = sizeof(startup);
        startup.StartupInfo.dwFlags = STARTF_USESTDHANDLES;

        SECURITY_ATTRIBUTES sa{};
        sa.nLength = sizeof(sa);
        sa.bInheritHandle = TRUE;
        nulHandle = CreateFileW(
            L"NUL", GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE, &sa,
            OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
        error = (nulHandle == INVALID_HANDLE_VALUE) ? GetLastError() : ERROR_SUCCESS;
        PrintError("CreateFileW.NUL", nulHandle != INVALID_HANDLE_VALUE, error);
        if (nulHandle == INVALID_HANDLE_VALUE) goto cleanup;

        startup.StartupInfo.hStdInput = nulHandle;
        startup.StartupInfo.hStdOutput = nulHandle;
        startup.StartupInfo.hStdError = nulHandle;
        startup.lpAttributeList = attributeList;

        wchar_t exe[MAX_PATH]{};
        DWORD len = GetModuleFileNameW(nullptr, exe, MAX_PATH);
        if (len == 0 || len >= MAX_PATH) {
            error = GetLastError();
            PrintError("GetModuleFileNameW", FALSE, error);
            goto cleanup;
        }
        std::wstring executable(exe);
        // Launch a harmless child with the same executable. The child exits
        // naturally after a short delay and never invokes application services.
        std::wstring command = Quote(executable) + L" -c \"import time; time.sleep(2)\"";
        // Get the actual Python executable for this diagnostic from PYTHON_EXE.
        wchar_t pythonExe[32768]{};
        DWORD envLen = GetEnvironmentVariableW(L"PYTHON_EXE", pythonExe, 32768);
        if (envLen == 0 || envLen >= 32768) {
            printf("PYTHON_EXE.required=1\n");
            goto cleanup;
        }
        executable.assign(pythonExe);
        command = Quote(executable) + L" -c \"import time; time.sleep(2)\"";

        PROCESS_INFORMATION pi{};
        DWORD flags = CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP |
                      EXTENDED_STARTUPINFO_PRESENT;
        printf("CreateProcessW.flags=0x%08lx\n", flags);
        printf("CreateProcessW.STARTUPINFOEXW.cb=%lu\n", startup.StartupInfo.cb);
        printf("CreateProcessW.STARTUPINFOEXW.size=%llu\n",
               static_cast<unsigned long long>(sizeof(startup)));
        printf("CreateProcessW.STARTUPINFOW.size=%llu\n",
               static_cast<unsigned long long>(sizeof(STARTUPINFOW)));
        printf("CreateProcessW.attribute_list=%p\n", startup.lpAttributeList);
        printf("CreateProcessW.bInheritHandles=1\n");
        printf("CreateProcessW.std_handles=%p,%p,%p\n",
               startup.StartupInfo.hStdInput,
               startup.StartupInfo.hStdOutput,
               startup.StartupInfo.hStdError);
        printf("CreateProcessW.application=%ls\n", executable.c_str());
        printf("CreateProcessW.command=%ls\n", command.c_str());
        printf("CreateProcessW.cwd=(inherit)\n");

        SetLastError(ERROR_SUCCESS);
        BOOL created = CreateProcessW(
            executable.c_str(), command.data(), nullptr, nullptr, TRUE,
            flags, nullptr, nullptr, &startup.StartupInfo, &pi);
        error = created ? ERROR_SUCCESS : GetLastError();
        PrintError("CreateProcessW", created, error);
        if (!created) goto cleanup;
        process = pi.hProcess;
        thread = pi.hThread;
        printf("CreateProcessW.pid=%lu\n", pi.dwProcessId);
        printf("CreateProcessW.process_handle=%p\n", process);
        printf("CreateProcessW.thread_handle=%p\n", thread);

        {
            BOOL inJob = FALSE;
            SetLastError(ERROR_SUCCESS);
            BOOL queried = IsProcessInJob(process, job, &inJob);
            error = queried ? ERROR_SUCCESS : GetLastError();
            printf("IsProcessInJob.process_handle=%p\n", process);
            printf("IsProcessInJob.job_handle=%p\n", job);
            PrintError("IsProcessInJob", queried, error);
            printf("IsProcessInJob.membership=%lu\n", inJob ? 1UL : 0UL);
            if (!queried || !inJob) goto cleanup;
        }

        {
            DWORD resume = ResumeThread(thread);
            error = (resume == static_cast<DWORD>(-1)) ? GetLastError() : ERROR_SUCCESS;
            PrintError("ResumeThread", resume != static_cast<DWORD>(-1), error);
            if (resume == static_cast<DWORD>(-1)) goto cleanup;
            CloseHandle(thread);
            thread = nullptr;
        }
        {
            DWORD waited = WaitForSingleObject(process, 10000);
            printf("WaitForSingleObject.process=%lu\n", waited);
            if (waited != WAIT_OBJECT_0) goto cleanup;
        }
        result = 0;
    }

cleanup:
    if (thread) {
        CloseHandle(thread);
        thread = nullptr;
    }
    if (job) {
        SetLastError(ERROR_SUCCESS);
        BOOL terminated = TerminateJobObject(job, 70);
        error = terminated ? ERROR_SUCCESS : GetLastError();
        PrintError("TerminateJobObject.cleanup", terminated, error);
        if (process) {
            DWORD waited = WaitForSingleObject(process, 5000);
            printf("WaitForSingleObject.cleanup=%lu\n", waited);
        }
    }
    if (process) {
        CloseHandle(process);
        process = nullptr;
    }
    if (nulHandle != INVALID_HANDLE_VALUE) {
        CloseHandle(nulHandle);
        nulHandle = INVALID_HANDLE_VALUE;
    }
    if (attributeList) {
        DeleteProcThreadAttributeList(attributeList);
        attributeList = nullptr;
    }
    if (job) {
        CloseHandle(job);
        job = nullptr;
    }
    printf("DIAGNOSTIC_EXIT=%d\n", result);
    return result;
}
