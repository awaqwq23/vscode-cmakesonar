from .ast import *
from .semantics import *
from enum import Enum

class ArgumentTypeBound:
    """
    Class to represent the type bound of an argument.
    """
    @classmethod
    def initialize_type_bound(cls):
        """
        Need to be called before using the class.
        """
        cls.type_bound = {
            "file": {
                "GLOB": ListType(cls.return_union_path()),
                "GLOB_RECURSE": cls.return_union_path(),
                "COPY":ListType(cls.return_union_path()),
                "DESITINATION":ListType(cls.return_union_path()),
                "FILES": ListType(cls.return_union_path()),
                "RELATIVE": cls.return_union_path(),
                "DIRECTORY": cls.return_union_path(),
                "DIRECTORIES": ListType(cls.return_union_path()),
                "FILE": ListType(cls.return_union_path()),
                "DESTINATION": cls.return_union_path(),
                "RENAME": cls.return_union_path(),
                "WRITE": cls.return_union_path(),
                "APPEND": cls.return_union_path(),
                "REMOVE": cls.return_union_path(),
                "REMOVE_RECURSE": cls.return_union_path(),
            },
            "add_subdirectory": {
                "default" : ListType(cls.return_union_path()),
            },
            "add_library": {
                "default": ListType(cls.return_union_path()),
            },
            "include":{
                "default": ListType(cls.return_union_path()),
            },
            "include_directories": {
                "default": ListType(cls.return_union_path()),
            },
            "add_executable": {
                "default": ListType(cls.return_union_path()),
            },
            "install": {
                "DIRECTORY": ListType(cls.return_union_path()),
                "DESTINATION": cls.getRelPathList(),
                "FILES": cls.getFileList(),  
            },
            "aux_source_directory": {
                "default": cls.return_union_path(),
            },
            "target_include_directories": {
                "INTERFACE": ListType(cls.return_union_path()),
                "PUBLIC": ListType(cls.return_union_path()),
                "PRIVATE": ListType(cls.return_union_path()),
            },
            "target_sources": {
                "INTERFACE": ListType(cls.return_union_path()),
                "PUBLIC": ListType(cls.return_union_path()),
                "PRIVATE": ListType(cls.return_union_path()),
            },
            "target_link_libraries": {
                "INTERFACE": ListType(cls.return_union_path()),
                "PUBLIC": ListType(cls.return_union_path()),
                "PRIVATE": ListType(cls.return_union_path()),
            },
            
            "if":{
                "EXISTS": cls.return_union_path(),
                "IS_DIRECTORY": cls.return_union_path(),
            },
            "add_custom_command": {
                "OUTPUT": ListType(cls.return_union_path()),
            },
            "find_file":{
                "PATHS": ListType(cls.return_union_path()),
            },
            "set_target_properties":{
                "RUNTIME_OUTPUT_DIRECTORY": ListType(cls.return_union_path()),
                "LIBRARY_OUTPUT_DIRECTORY": ListType(cls.return_union_path()),
                "ARCHIVE_OUTPUT_DIRECTORY": ListType(cls.return_union_path()),
                "INCLUDE_DIRECTORIES": ListType(cls.return_union_path()),
                "LINK_DIRECTORIES": ListType(cls.return_union_path()),
            },
            "configure_file": {
                "default": ListType(cls.return_union_path()),
            },
            "string": {
                "REPLACE": ListType(cls.return_union_path()),
            },
        }
    @classmethod
    def initialize_need_deref(cls):
        cls.need_deref = {
            "foreach":{
                "default": DeRefType.NEED_OR_CONST,
                "ITEMS": DeRefType.NEED_OR_CONST,
                "LISTS": DeRefType.VAR,
                "ZIP_LISTS": DeRefType.VAR,  
            },
        }
    
    @classmethod
    def has_type_bound(cls, command : str, subCommand : str = "") -> bool:
        return command in ArgumentTypeBound.type_bound and subCommand != "" and subCommand in ArgumentTypeBound.type_bound[command]

    @classmethod
    def has_need_deref(cls, command : str, subCommand : str = "") -> bool:
        return command in ArgumentTypeBound.need_deref and subCommand != "" and subCommand in ArgumentTypeBound.need_deref[command]

    @staticmethod
    def getBound(command : str, subCommand : str):
        try:
            return ArgumentTypeBound.type_bound[command][subCommand]
        except KeyError:
            raise Exception(f"Type bound for {command} with subcommand {subCommand} not found.")
    @staticmethod
    def return_union_path() ->Type:
        return PathType(leading_slash_flag=FlagParam.UNION, trailing_slash_flag=FlagParam.UNION)
        
    @staticmethod
    def getAbsPathList() -> Type:
        return ListType(PathType.absolute(trailing_slash_flag=FlagParam.FALSE)) 
    
    @staticmethod
    def getRelPathList() -> Type:
        return ListType(PathType.relative(trailing_slash_flag=FlagParam.UNION))
    
    @staticmethod
    def getRelDirList() -> Type:
        return ListType(PathType(leading_slash_flag=FlagParam.FALSE, trailing_slash_flag=FlagParam.TRUE))
    
    @staticmethod
    def getDirList() -> Type:
        return ListType(PathType(leading_slash_flag=FlagParam.UNION, trailing_slash_flag=FlagParam.TRUE))
    
    @staticmethod
    def getFileList() -> Type:
        return ListType(PathType(leading_slash_flag=FlagParam.UNION, trailing_slash_flag=FlagParam.FALSE))
    
    @staticmethod
    def getRelFile() -> Type:
        return PathType.relative(trailing_slash_flag=FlagParam.FALSE)

property_type_map = {
                    # 路径列表类型
                    "SOURCES": ListType(PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.FALSE,
                        absolute_flag=FlagParam.FALSE,
                        relative_flag=FlagParam.TRUE,
                    )),
                    "INCLUDE_DIRECTORIES": ListType(PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.TRUE,
                        absolute_flag=FlagParam.ANY,
                        relative_flag=FlagParam.ANY,
                    )),
                    "INTERFACE_INCLUDE_DIRECTORIES": ListType(PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.TRUE,
                        absolute_flag=FlagParam.ANY,
                        relative_flag=FlagParam.ANY,
                    )),
                    "LINK_DIRECTORIES": ListType(PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.FALSE,
                        absolute_flag=FlagParam.ANY,
                        relative_flag=FlagParam.ANY,
                    )),
                    "LINK_LIBRARIES": ListType(PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.FALSE,
                        absolute_flag=FlagParam.ANY,
                        relative_flag=FlagParam.ANY,
                    )),
                    
                    # 单一路径类型 - 目录
                    "RUNTIME_OUTPUT_DIRECTORY": PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.TRUE,
                        absolute_flag=FlagParam.TRUE,
                        relative_flag=FlagParam.FALSE,
                    ),
                    "LIBRARY_OUTPUT_DIRECTORY": PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.TRUE,
                        absolute_flag=FlagParam.TRUE,
                        relative_flag=FlagParam.FALSE,
                    ),
                    "ARCHIVE_OUTPUT_DIRECTORY": PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.TRUE,
                        absolute_flag=FlagParam.TRUE,
                        relative_flag=FlagParam.FALSE,
                    ),
                    "BINARY_DIR": PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.TRUE,
                        absolute_flag=FlagParam.TRUE,
                        relative_flag=FlagParam.FALSE,
                    ),
                    "SOURCE_DIR": PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.TRUE,
                        absolute_flag=FlagParam.TRUE,
                        relative_flag=FlagParam.FALSE,
                    ),
                    
                    # 单一路径类型 - 文件
                    "IMPORTED_LOCATION": PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.FALSE,
                        absolute_flag=FlagParam.TRUE,
                        relative_flag=FlagParam.FALSE,
                    ),
                    "LOCATION": PathType(
                        leading_slash_flag=FlagParam.FALSE,
                        trailing_slash_flag=FlagParam.FALSE,
                        absolute_flag=FlagParam.TRUE,
                        relative_flag=FlagParam.FALSE,
                    ),
                }