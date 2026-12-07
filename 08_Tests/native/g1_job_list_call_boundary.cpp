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
    // Declare every function-scope object before the first possible goto.
    // This avoids jumping across initialization and keeps cleanup state explicit.
    int result = 1;
    HANDLE job = nullptr;
    HANDLE nulHandle = INVALID_HANDLE_VALUE;
    HANDLE process = nullptr;
    HANDLE thread = nullptr;
    HANDLE jobs[1] = { nullptr };
    LPPROC_THREAD_ATTRIBUTE_LIST attributeList = nullptr;
    std::vector<BYTE> attributeStorage;
    bool initialized = false;
    bool childCreated = false;
    bool childResumed = false;
    bool childConfirmedExited = false;
    bool jobTerminationAttempted = false;
    bool processTerminationAttempted = false;
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION jobInfo{};
    SIZE_T attributeBytes = 0;
    STARTUPINFOEXW startup{};
    SECURITY_ATTRIBUTES sa{};
    PROCESS_INFORMATION pi{};
    wchar_t pythonExe[32768] = {};
    DWORD envLen = 0;
    DWORD flags = CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP |
                  EXTENDED_STARTUPINFO_PRESENT;
    std::wstring executable;
    std::wstring command;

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

    SetLastError(ERROR_SUCCESS);
    {
        BOOL query = InitializeProcThreadAttributeList(nullptr, 1, 0, &attributeBytes);
        error = GetLastError();
        printf("InitializeProcThreadAttributeList.size_query.return=%lu\n", query ? 1UL : 0UL);
        printf("InitializeProcThreadAttributeList.size_query.last_error=%lu\n", error);
        printf("InitializeProcThreadAttributeList.size_query.bytes=%llu\n",
               static_cast<unsigned long long>(attributeBytes));
        if (query || error != ERROR_INSUFFICIENT_BUFFER || attributeBytes == 0) goto cleanup;
    }

    attributeStorage.resize(attributeBytes);
    attributeList = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(attributeStorage.data());
    SetLastError(ERROR_SUCCESS);
    {
        BOOL ok = InitializeProcThreadAttributeList(attributeList, 1, 0, &attributeBytes);
        error = ok ? ERROR_SUCCESS : GetLastError();
        PrintError("InitializeProcThreadAttributeList.initialize", ok, error);
        printf("InitializeProcThreadAttributeList.buffer=%p\n", attributeStorage.data());
        printf("InitializeProcThreadAttributeList.bytes=%llu\n",
               static_cast<unsigned long long>(attributeBytes));
        if (!ok) goto cleanup;
        initialized = true;
    }

    jobs[0] = job;
    SetLastError(ERROR_SUCCESS);
    {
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
    }

    startup.StartupInfo.cb = sizeof(startup);
    startup.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
    sa.nLength = sizeof(sa);
    sa.bInheritHandle = TRUE;
    sa.lpSecurityDescriptor = nullptr;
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

    envLen = GetEnvironmentVariableW(L"PYTHON_EXE", pythonExe, ARRAYSIZE(pythonExe));
    if (envLen == 0 || envLen >= ARRAYSIZE(pythonExe)) {
        error = (envLen == 0) ? GetLastError() : ERROR_INSUFFICIENT_BUFFER;
        printf("PYTHON_EXE.required=1\n");
        printf("PYTHON_EXE.last_error=%lu\n", error);
        goto cleanup;
    }
    executable.assign(pythonExe);
    command = Quote(executable) + L" -c \"import time; time.sleep(2)\"";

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
    {
        BOOL created = CreateProcessW(
            executable.c_str(), &command[0], nullptr, nullptr, TRUE,
            flags, nullptr, nullptr, &startup.StartupInfo, &pi);
        error = created ? ERROR_SUCCESS : GetLastError();
        PrintError("CreateProcessW", created, error);
        if (!created) goto cleanup;
    }
    childCreated = true;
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
        childResumed = true;
        CloseHandle(thread);
        thread = nullptr;
    }
    {
        DWORD waited = WaitForSingleObject(process, 10000);
        printf("WaitForSingleObject.process=%lu\n", waited);
        if (waited == WAIT_OBJECT_0) {
            childConfirmedExited = true;
        } else {
            error = (waited == WAIT_FAILED) ? GetLastError() : ERROR_TIMEOUT;
            printf("WaitForSingleObject.process.last_error=%lu\n", error);
            goto cleanup;
        }
    }
    result = 0;

cleanup:
    // Cleanup is idempotent and handles both Job membership and non-membership.
    // Never leave an owned suspended child behind if the Job List was not applied.
    if (childCreated && process && !childConfirmedExited) {
        if (job) {
            jobTerminationAttempted = true;
            SetLastError(ERROR_SUCCESS);
            BOOL terminated = TerminateJobObject(job, 70);
            error = terminated ? ERROR_SUCCESS : GetLastError();
            PrintError("TerminateJobObject.cleanup", terminated, error);

            DWORD waited = WaitForSingleObject(process, 5000);
            printf("WaitForSingleObject.after_job_termination=%lu\n", waited);
            childConfirmedExited = (waited == WAIT_OBJECT_0);
            if (waited == WAIT_FAILED) {
                printf("WaitForSingleObject.after_job_termination.last_error=%lu\n",
                       GetLastError());
            }
        }

        // If the child was not in this Job, Job termination cannot guarantee
        // cleanup. Terminate only the exact process handle returned by CreateProcessW.
        if (!childConfirmedExited) {
            processTerminationAttempted = true;
            SetLastError(ERROR_SUCCESS);
            BOOL terminated = TerminateProcess(process, 70);
            error = terminated ? ERROR_SUCCESS : GetLastError();
            PrintError("TerminateProcess.cleanup", terminated, error);
            DWORD waited = WaitForSingleObject(process, 5000);
            printf("WaitForSingleObject.after_process_termination=%lu\n", waited);
            childConfirmedExited = (waited == WAIT_OBJECT_0);
            if (waited == WAIT_FAILED) {
                printf("WaitForSingleObject.after_process_termination.last_error=%lu\n",
                       GetLastError());
            }
        }

        if (!childConfirmedExited) result = 1;
    } else if (job && !childCreated) {
        printf("TerminateJobObject.cleanup_skipped=1\n");
    }

    if (thread) {
        CloseHandle(thread);
        thread = nullptr;
    }
    if (process) {
        CloseHandle(process);
        process = nullptr;
    }
    if (nulHandle != INVALID_HANDLE_VALUE) {
        CloseHandle(nulHandle);
        nulHandle = INVALID_HANDLE_VALUE;
    }
    if (initialized) {
        DeleteProcThreadAttributeList(attributeList);
        initialized = false;
    }
    if (job) {
        CloseHandle(job);
        job = nullptr;
    }

    printf("child_created=%d\n", childCreated ? 1 : 0);
    printf("child_resumed=%d\n", childResumed ? 1 : 0);
    printf("job_termination_attempted=%d\n", jobTerminationAttempted ? 1 : 0);
    printf("process_termination_attempted=%d\n", processTerminationAttempted ? 1 : 0);
    printf("child_confirmed_exited=%d\n", childConfirmedExited ? 1 : 0);
    printf("DIAGNOSTIC_EXIT=%d\n", (result == 0 && childCreated && childConfirmedExited) ? 0 : 1);
    return (result == 0 && childCreated && childConfirmedExited) ? 0 : 1;
}
