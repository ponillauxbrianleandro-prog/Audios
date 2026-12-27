/**
 * Godot MCP Server
 *
 * This MCP server provides tools for interacting with the Godot game engine.
 * It enables AI assistants to launch the Godot editor, run Godot projects,
 * capture debug output, and control project execution.
 */
/**
 * Interface for server configuration
 */
interface GodotServerConfig {
    godotPath?: string;
    debugMode?: boolean;
    godotDebugMode?: boolean;
    strictPathValidation?: boolean;
}
/**
 * Main server class for the Godot MCP server
 */
export declare class GodotServer {
    private activeProcess;
    private godotPath;
    private operationsScriptPath;
    private interactionScriptPath;
    private validatedPaths;
    private strictPathValidation;
    private gameConnection;
    private lastErrorIndex;
    private lastLogIndex;
    private readonly INTERACTION_PORT;
    private readonly AUTOLOAD_NAME;
    constructor(config?: GodotServerConfig);
    /**
     * Log debug messages if debug mode is enabled
     * Using stderr instead of stdout to avoid interfering with JSON-RPC communication
     */
    private logDebug;
    /**
     * Synchronous validation for constructor use
     * This is a quick check that only verifies file existence, not executable validity
     * Full validation will be performed later in detectGodotPath
     * @param path Path to check
     * @returns True if the path exists or is 'godot' (which might be in PATH)
     */
    private isValidGodotPathSync;
    /**
     * Validate if a Godot path is valid and executable
     */
    private isValidGodotPath;
    /**
     * Detect the Godot executable path based on the operating system
     */
    private detectGodotPath;
    /**
     * Set a custom Godot path
     * @param customPath Path to the Godot executable
     * @returns True if the path is valid and was set, false otherwise
     */
    setGodotPath(customPath: string): Promise<boolean>;
    /**
     * Inject the interaction server script into the Godot project
     */
    private injectInteractionServer;
    /**
     * Remove the interaction server script and autoload from the project
     */
    private removeInteractionServer;
    /**
     * Connect to the game's TCP interaction server with retries
     */
    private connectToGame;
    /**
     * Disconnect from the game interaction server
     */
    private disconnectFromGame;
    /**
     * Send a command to the running game and wait for a response
     */
    private sendGameCommand;
    /**
     * Clean up resources when shutting down
     */
    private cleanup;
    private gameCommand;
    private headlessOp;
    /**
     * Execute a Godot operation using the operations script
     * @param operation The operation to execute
     * @param params The parameters for the operation
     * @param projectPath The path to the Godot project
     * @returns The stdout and stderr from the operation
     */
    private executeOperation;
    /**
     * Get the structure of a Godot project
     * @param projectPath Path to the Godot project
     * @returns Object representing the project structure
     */
    private getProjectStructure;
    /**
     * Find Godot projects in a directory
     * @param directory Directory to search
     * @param recursive Whether to search recursively
     * @returns Array of Godot projects
     */
    private findGodotProjects;
    /**
     * Set up the tool handlers for the MCP server
     */
    getToolDefinitions(): Array<{
        name: string;
        description: string;
        inputSchema: any;
    }>;
    callTool(name: string, args: any): Promise<any>;
    /**
     * Handle the launch_editor tool
     * @param args Tool arguments
     */
    private handleLaunchEditor;
    /**
     * Handle the run_project tool
     * @param args Tool arguments
     */
    private handleRunProject;
    /**
     * Handle the get_debug_output tool
     */
    private handleGetDebugOutput;
    /**
     * Handle the stop_project tool
     */
    private handleStopProject;
    /**
     * Handle the get_godot_version tool
     */
    private handleGetGodotVersion;
    /**
     * Handle the list_projects tool
     */
    private handleListProjects;
    /**
     * Get the structure of a Godot project asynchronously by counting files recursively
     * @param projectPath Path to the Godot project
     * @returns Promise resolving to an object with counts of scenes, scripts, assets, and other files
     */
    private getProjectStructureAsync;
    /**
     * Handle the get_project_info tool
     */
    private handleGetProjectInfo;
    /**
     * Handle the create_scene tool
     */
    private handleCreateScene;
    /**
     * Handle the add_node tool
     */
    private handleAddNode;
    /**
     * Handle the load_sprite tool
     */
    private handleLoadSprite;
    /**
     * Handle the export_mesh_library tool
     */
    private handleExportMeshLibrary;
    /**
     * Handle the save_scene tool
     */
    private handleSaveScene;
    /**
     * Handle the get_uid tool
     */
    private handleGetUid;
    /**
     * Handle the game_screenshot tool
     */
    private handleGameScreenshot;
    private handleGameClick;
    private handleGameKeyPress;
    private handleGameMouseMove;
    private handleGameGetUi;
    private handleGameGetSceneTree;
    private handleGameEval;
    private handleGameGetProperty;
    private handleGameSetProperty;
    private handleGameCallMethod;
    private handleGameGetNodeInfo;
    private handleGameInstantiateScene;
    private handleGameRemoveNode;
    private handleGameChangeScene;
    private handleGamePause;
    private handleGamePerformance;
    private handleGameWait;
    /**
     * Handle the read_scene tool - Read a scene file structure
     */
    private handleReadScene;
    /**
     * Handle the modify_scene_node tool
     */
    private handleModifySceneNode;
    private handleRemoveSceneNode;
    /**
     * Handle the read_project_settings tool - Parse project.godot as JSON
     */
    private handleReadProjectSettings;
    /**
     * Handle the modify_project_settings tool - Change a project.godot setting
     */
    private handleModifyProjectSettings;
    /**
     * Handle the list_project_files tool - List files with extension filtering
     */
    private handleListProjectFiles;
    private handleGameConnectSignal;
    private handleGameDisconnectSignal;
    private handleGameEmitSignal;
    private handleGamePlayAnimation;
    private handleGameTweenProperty;
    private handleGameGetNodesInGroup;
    private handleGameFindNodesByClass;
    private handleGameReparentNode;
    private handleAttachScript;
    private handleCreateResource;
    private handleReadFile;
    private handleWriteFile;
    private handleDeleteFile;
    private handleCreateDirectory;
    private handleGameGetErrors;
    private handleGameGetLogs;
    private handleGameKeyHold;
    private handleGameKeyRelease;
    private handleGameScroll;
    private handleGameMouseDrag;
    private handleGameGamepad;
    private handleCreateProject;
    private handleManageAutoloads;
    private handleManageInputMap;
    private keyNameToScancode;
    private handleManageExportPresets;
    private handleGameGetCamera;
    private handleGameSetCamera;
    private handleGameRaycast;
    private handleGameGetAudio;
    private handleGameSpawnNode;
    private handleGameSetShaderParam;
    private handleGameAudioPlay;
    private handleGameAudioBus;
    private handleGameNavigatePath;
    private handleGameTilemap;
    private handleGameAddCollision;
    private handleGameEnvironment;
    private handleGameManageGroup;
    private handleGameCreateTimer;
    private handleGameSetParticles;
    private handleGameCreateAnimation;
    private handleExportProject;
    private handleGameSerializeState;
    private handleGamePhysicsBody;
    private handleGameCreateJoint;
    private handleGameBonePose;
    private handleGameUiTheme;
    private handleGameViewport;
    private handleGameDebugDraw;
    private handleGameHttpRequest;
    private handleGameWebsocket;
    private handleGameMultiplayer;
    private handleGameRpc;
    private handleGameTouch;
    private handleGameInputState;
    private handleGameInputAction;
    private handleGameListSignals;
    private handleGameAwaitSignal;
    private handleGameScript;
    private handleGameWindow;
    private handleGameOsInfo;
    private handleGameTimeScale;
    private handleGameProcessMode;
    private handleGameWorldSettings;
    private handleGameCsg;
    private handleGameMultimesh;
    private handleGameProceduralMesh;
    private handleGameLight3d;
    private handleGameMeshInstance;
    private handleGameGridmap;
    private handleGame3dEffects;
    private handleGameGi;
    private handleGamePath3d;
    private handleGameSky;
    private handleGameCameraAttributes;
    private handleGameNavigation3d;
    private handleGamePhysics3d;
    private handleGameCanvas;
    private handleGameCanvasDraw;
    private handleGameLight2d;
    private handleGameParallax;
    private handleGameShape2d;
    private handleGamePath2d;
    private handleGamePhysics2d;
    private handleGameAnimationTree;
    private handleGameAnimationControl;
    private handleGameSkeletonIk;
    private handleGameAudioEffect;
    private handleGameAudioBusLayout;
    private handleGameAudioSpatial;
    private handleRenameFile;
    private handleManageResource;
    private handleCreateScript;
    private handleManageSceneSignals;
    private handleManageLayers;
    private handleManagePlugins;
    private handleManageShader;
    private handleManageThemeResource;
    private handleSetMainScene;
    private handleManageSceneStructure;
    private handleManageTranslations;
    private handleGameLocale;
    private handleGameUiControl;
    private handleGameUiText;
    private handleGameUiPopup;
    private handleGameUiTree;
    private handleGameUiItemList;
    private handleGameUiTabs;
    private handleGameUiMenu;
    private handleGameUiRange;
    private handleGameRenderSettings;
    private handleGameResource;
    private handleGameVisualShader;
    private handleGameTerrain;
    private handleGameVideo;
    private handleManageCiPipeline;
    private handleManageDockerExport;
    /**
     * Handle the update_project_uids tool
     */
    private handleUpdateProjectUids;
}
export {};
