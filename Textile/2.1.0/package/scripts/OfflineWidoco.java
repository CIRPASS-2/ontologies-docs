import java.security.Permission;
import widoco.Configuration;
import widoco.CreateResources;
import widoco.WidocoUtils;

/** Java 17 source launcher: local import policy, no network or remote changelog. */
@SuppressWarnings("removal")
public class OfflineWidoco {
    static class NoNetwork extends SecurityManager {
        public void checkPermission(Permission permission) {}
        public void checkConnect(String host, int port) {
            throw new SecurityException("Offline WIDOCO forbids network access: " + host);
        }
        public void checkConnect(String host, int port, Object context) { checkConnect(host, port); }
    }
    public static void main(String[] args) throws Exception {
        System.setSecurityManager(new NoNetwork());
        Configuration config = new Configuration();
        config.setFromFile(true);
        config.setOntologyPath(args[0]);
        config.setDocumentationURI(args[1]);
        config.setOverwriteAll(true);
        config.setUseW3CStyle(true);
        config.setUseImported(false);
        config.setCreateWebVowlVisualization(true);
        config.setIncludeAnnotationProperties(true);
        config.setCurrentLanguage("en");
        config.setIncludeChangeLog(false);
        WidocoUtils.loadModelToDocument(config);
        config.loadNamespaceDeclarations(config.getMainOntology().getOWLAPIModel());
        config.loadPropertiesFromOntology(config.getMainOntology().getOWLAPIModel());
        CreateResources.generateDocumentation(args[1], config, config.getTmpFile());
        config.vocabularySuccessfullyGenerated();
    }
}
