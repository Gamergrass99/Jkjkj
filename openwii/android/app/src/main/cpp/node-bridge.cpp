#include <jni.h>
#include <node.h>

#include <string>
#include <vector>

extern "C" JNIEXPORT jint JNICALL
Java_org_openwii_android_MainActivity_startNode(JNIEnv* env, jclass,
                                                jstring entry, jstring state) {
    const char* entryPath = env->GetStringUTFChars(entry, nullptr);
    if (!entryPath) return -1;
    const char* statePath = env->GetStringUTFChars(state, nullptr);
    if (!statePath) {
        env->ReleaseStringUTFChars(entry, entryPath);
        return -1;
    }

    // Node/libuv may rewrite its argv, so supply contiguous writable storage.
    std::vector<char> arguments;
    std::vector<size_t> offsets;
    for (const char* argument : {"node", entryPath, statePath}) {
        offsets.push_back(arguments.size());
        arguments.insert(arguments.end(), argument, argument + std::char_traits<char>::length(argument) + 1);
    }
    env->ReleaseStringUTFChars(entry, entryPath);
    env->ReleaseStringUTFChars(state, statePath);

    char* argv[] = {arguments.data() + offsets[0], arguments.data() + offsets[1],
                    arguments.data() + offsets[2], nullptr};
    return node::Start(3, argv);
}
