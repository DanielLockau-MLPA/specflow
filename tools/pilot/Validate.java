// SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
// SPDX-License-Identifier: MIT

import java.nio.file.Files;
import java.nio.file.Path;
import org.omg.sysml.interactive.SysMLInteractive;
import org.omg.sysml.interactive.SysMLInteractiveResult;

/**
 * Validates one SysML v2 text with the OMG Pilot Implementation (jupyter-sysml-kernel jar on the class path).
 * Run in source-file mode (needs a JDK): java -cp "KERNEL_DIR/*" Validate.java LIBRARY_DIR FILE
 * Result lines on stdout start with "@@": "@@SEVERITY<TAB>LINE<TAB>MESSAGE". Everything else is library chatter.
 */
public class Validate {
    public static void main(String[] args) throws Exception {
        SysMLInteractive pilot = SysMLInteractive.createInstance();
        pilot.loadLibrary(args[0]);
        SysMLInteractiveResult result = pilot.process(Files.readString(Path.of(args[1])));
        if (result.getException() != null) {
            System.out.println("@@ERROR\t1\t" + one(String.valueOf(result.getException())));
        }
        for (var issue : result.getIssues()) {
            int line = issue.getLineNumber() == null ? 1 : issue.getLineNumber();
            System.out.println("@@" + issue.getSeverity() + "\t" + line + "\t" + one(issue.getMessage()));
        }
        System.out.flush();
        System.exit(0);
    }

    private static String one(String s) {
        return s == null ? "" : s.replace('\t', ' ').replace('\r', ' ').replace('\n', ' ');
    }
}
