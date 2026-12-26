from cmakesonar.models import *
from cmakesonar.common import typing
import json


def generate_constraints(
    control_flow_graph: ControlFlowGraph, *, issues: dict[str, list[Issue]]
):
    """Evaluates the semantics of statements and generates constraints."""

    # Dictionary to store constraints for each program node
    constraints_map: dict[ProgramNode, list[Constraint]] = {}
    
    def ends_with_keyword(s):
        keywords = [
            'DIR', 'PATH', 'FOLDER', 'SOURCE', 'SRC', 
            'HEADER', 'DEST', 'FILE', 'ROOT', 'SCRIPT', 
            'INCLUDE', 'INC'
        ]
        pattern = r'(?:' + '|'.join(re.escape(k) + r's?' for k in keywords) + r')\Z'
        return bool(re.search(pattern, s, re.IGNORECASE))

    ArgumentTypeBound.initialize_type_bound()
    ArgumentTypeBound.initialize_need_deref()

    for pnode in control_flow_graph.iter_dfs_pnodes():
        stmt = pnode.stmt

        if stmt.error:
            continue

        try:

            def add_constraint(constraint: Constraint, /):
                if constraint not in constraints_map.setdefault(pnode, []):
                    constraints_map[pnode].append(constraint)

            # add_concat_constraint for all StringConcat
            # currently only for SetStmt
            def add_concat_constraint(expr: Expression):
                if isinstance(expr, StringConcat):
                    # if one operand is Var, add a constarint with the last one and next one
                    for i in range(len(expr.operands) - 1):
                        ex = expr.operands[i]
                        if isinstance(ex, VarExpansion):
                            add_constraint(
                                VarConcat(
                                    VarRef(expr.operands[i].var_name_expr),  # type: ignore
                                    left_concat=(
                                        expr.operands[i - 1] if i > 0 else None
                                    ),
                                    right_concat=(
                                        expr.operands[i + 1]
                                        if i + 1 < len(expr.operands)
                                        else None
                                    ),
                                )
                            )
                            
                            if ends_with_keyword(ex.var_name_expr.to_string()):
                                add_constraint(PathConstraint(VarRef(ex.var_name_expr))) 
                elif isinstance(expr, ListConcat):
                    for operand in expr.operands:
                        add_concat_constraint(operand)
                elif isinstance(expr, Argument):
                    add_concat_constraint(expr.expr)

            if isinstance(stmt, MacroStmt):
                for param_name_expr in stmt.param_name_exprs:
                    add_constraint(
                        VarTypeAssign(VarRef(name_expr=param_name_expr), UnknownType())
                    )

            elif isinstance(stmt, ForeachStmt):
                assert len(stmt.loop_var_names) == len(stmt.loop_list_exprs)
                for loop_var_name, loop_list_expr in zip(
                    stmt.loop_var_names, stmt.loop_list_exprs
                ):
                    add_constraint(
                        GetListElem(
                            VarRef(loop_var_name),
                            loop_list_expr,
                            stmt.header_stmt,
                        )
                    )

            elif isinstance(stmt, EndStmt):
                if isinstance(stmt.stmt, ForeachStmt) and not stmt.stmt.error:
                    for loop_var_name in stmt.stmt.loop_var_names:
                        add_constraint(VarRestore(VarRef(loop_var_name), stmt.stmt))

            elif isinstance(stmt, SetStmt):
                add_constraint(VarAssign(VarRef(stmt.lval_name_expr), stmt.rval))

                if ends_with_keyword(stmt.lval_name_expr.to_string()):
                    add_constraint(PathConstraint(VarRef(stmt.lval_name_expr)))

                if isinstance(stmt.rval, Argument):
                    add_concat_constraint(stmt.rval.expr)
            
            elif isinstance(stmt, StringStmt):
                if "REPLACE" in stmt.subCommandDict:
                    add_constraint(
                        SubPathConstructionConstraint(
                            stmt.subCommandDict["REPLACE"][0],  # search string
                            stmt.subCommandDict["REPLACE"][1],  # replace string
                            stmt.subCommandDict["REPLACE"][2],  # input string
                            stmt.out_var_name_expr,  # output variable
                        )
                    )
            
            elif isinstance(stmt, IfStmt):
                # if exist DEFINED, and the variable is wrapped with VarExpansion
                # assign it with ref
                if "DEFINED" in stmt.subCommandDict.keys():
                    if isinstance(stmt.subCommandDict["DEFINED"][0], Argument):
                        if isinstance(stmt.subCommandDict["DEFINED"][0].expr, VarExpansion):
                            add_constraint(
                                VarTypeAssign(
                                    VarRef(stmt.subCommandDict["DEFINED"][0].expr.var_name_expr),
                                    RefType(StringType()),
                                )
                            )
                # elif "EQUAL" in stmt.subCommandDict.keys():
                #     if "NOT" in stmt.subCommandDict.keys():
                #         add_constraint(
                #             ExprTypeBound(
                #                 stmt.subCommandDict["NOT"][0],
                #                 ArgumentTypeBound.return_union_path(),
                #                 allow_invalid_concat=False,
                #             )
                #         )
                #     else:
                #         add_constraint(
                #             ExprTypeBound(
                #                 stmt.subCommandDict["default"][0],
                #                 ArgumentTypeBound.return_union_path(),
                #                 allow_invalid_concat=False,
                #             )
                #         )
                #     add_constraint(
                #         ExprTypeBound(
                #             stmt.subCommandDict["EQUAL"][0],
                #             ArgumentTypeBound.return_union_path(),
                #             allow_invalid_concat=False,
                #         )
                #     )
                # elif "STREQUAL" in stmt.subCommandDict.keys():
                #     if "NOT" in stmt.subCommandDict.keys():
                #         add_constraint(
                #             ExprTypeBound(
                #                 stmt.subCommandDict["NOT"][0],
                #                 ArgumentTypeBound.return_union_path(),
                #                 allow_invalid_concat=False,
                #             )
                #         )
                #     else:
                #         add_constraint(
                #             ExprTypeBound(
                #                 stmt.subCommandDict["default"][0],
                #                 ArgumentTypeBound.return_union_path(),
                #                 allow_invalid_concat=False,
                #             )
                #         )
                #     add_constraint(
                #         ExprTypeBound(
                #             stmt.subCommandDict["STREQUAL"][0],
                #             ArgumentTypeBound.return_union_path(),
                #             allow_invalid_concat=False,
                #         )
                #     )
                # elif "TARGET" in stmt.subCommandDict.keys() and isinstance(stmt.subCommandDict["TARGET"][0], Argument) and isinstance(stmt.subCommandDict["TARGET"][0].expr, VarExpansion):
                #     add_constraint(
                #         VarTypeAssign(
                #             VarRef(stmt.subCommandDict["TARGET"][0].expr.var_name_expr),
                #             RefType(StringType()),
                #         )
                #     )

            elif isinstance(stmt, ListStmt):
                if stmt.subcommand == "APPEND":
                    add_constraint(
                        ListAddElems(
                            VarRef(stmt.list_name_expr),
                            stmt.append_arg_list,
                        )
                    )

            elif isinstance(stmt, FileStmt):
                if stmt.subcommand in ("GLOB", "GLOB_RECURSE"):
                    if "RELATIVE" not in stmt.subCommandDict:
                        add_constraint(
                            VarTypeAssign(
                                VarRef(stmt.out_var_name_expr),
                                ListType(
                                    PathType(
                                        leading_slash_flag=FlagParam.TRUE,
                                        trailing_slash_flag=FlagParam.FALSE,
                                        absolute_flag=FlagParam.TRUE,
                                        relative_flag=FlagParam.FALSE,
                                    )
                                ),
                            )
                        )
                    else:
                        add_constraint(
                            VarTypeAssign(
                                VarRef(stmt.out_var_name_expr),
                                ListType(
                                    PathType(
                                        leading_slash_flag=FlagParam.FALSE,
                                        trailing_slash_flag=FlagParam.FALSE,
                                        absolute_flag=FlagParam.FALSE,
                                        relative_flag=FlagParam.TRUE,
                                    )
                                ),
                            )
                        )
                elif stmt.subcommand in ("REAL_PATH", "TO_CMAKE_PATH", "TO_NATIVE_PATH"):
                    add_constraint(
                        VarTypeAssign(
                            VarRef(stmt.out_var_name_expr),
                            PathType(
                                leading_slash_flag=FlagParam.FALSE,
                                trailing_slash_flag=FlagParam.FALSE,
                                absolute_flag=FlagParam.TRUE,
                                relative_flag=FlagParam.FALSE,
                            )
                        )
                    )
                elif stmt.subcommand == "RELATIVE_PATH":
                    add_constraint(
                        VarTypeAssign(
                            VarRef(stmt.out_var_name_expr),
                            PathType(
                                leading_slash_flag=FlagParam.FALSE,
                                trailing_slash_flag=FlagParam.FALSE,
                                absolute_flag=FlagParam.FALSE,
                                relative_flag=FlagParam.TRUE,
                            )
                        )
                    ) 

            elif isinstance(stmt, MessageStmt):
                for value in stmt.values:
                    add_constraint(
                        ExprTypeBound(value, Top(), allow_invalid_concat=True)
                    )
            elif isinstance(stmt, GetFilenameComponentStmt):
                pass
                # if "PATH" in stmt.subCommandDict or "DIRECTORY" in stmt.subCommandDict:
                #     # TODO: temporary handle DIRECTORY and PATH as ABSOLUTE to reveal more bugs
                #     add_constraint(
                #         VarTypeAssign(
                #             VarRef(stmt.out_var_name_expr),
                #             PathType(
                #                 leading_slash_flag=FlagParam.TRUE,
                #                 trailing_slash_flag=FlagParam.FALSE,
                #                 absolute_flag=FlagParam.TRUE,
                #                 relative_flag=FlagParam.FALSE,
                #             )
                #         )
                #     )
                # elif "NAME" in stmt.subCommandDict:
                #     add_constraint(
                #         VarTypeAssign(
                #             VarRef(stmt.out_var_name_expr),
                #             PathType(
                #                 leading_slash_flag=FlagParam.FALSE,
                #                 trailing_slash_flag=FlagParam.FALSE,
                #                 absolute_flag=FlagParam.FALSE,
                #                 relative_flag=FlagParam.TRUE,
                #             )
                #         )
                #     )
                # elif "NAME_WE" in stmt.subCommandDict:
                #     add_constraint(
                #         VarTypeAssign(
                #             VarRef(stmt.out_var_name_expr),
                #             PathType(
                #                 leading_slash_flag=FlagParam.FALSE,
                #                 trailing_slash_flag=FlagParam.ANY,
                #             )
                #         )
                #     )
            elif isinstance(stmt, AuxSourceStmt):
                # For AuxSourceStmt, we assume the source files are relative paths
                add_constraint(
                    VarTypeAssign(
                        VarRef(stmt.lval_name_expr),
                        ListType(
                            PathType(
                                leading_slash_flag=FlagParam.FALSE,
                                trailing_slash_flag=FlagParam.FALSE,
                                absolute_flag=FlagParam.FALSE,
                                relative_flag=FlagParam.TRUE,
                            )
                        ),
                    )
                )
            # TODO
            # elif isinstance(stmt, GetPropertyStmt) or isinstance(stmt, GetTargetPropertyStmt):              
            #     property_type = property_type_map.get(stmt.property_name_expr, StringType())
            #     add_constraint(
            #         VarTypeAssign(
            #             VarRef(stmt.out_var_name_expr),
            #             property_type
            #         )
            #     )
                
        
            # general handler for arguments type bound
            if hasattr(stmt, "subCommandDict"):
                for subCommand, args in stmt.subCommandDict.items():
                    if ArgumentTypeBound.has_type_bound(stmt.cmd.name, subCommand):
                        bound = ArgumentTypeBound.getBound(stmt.cmd.name, subCommand)
                        for arg in args:
                            add_constraint(
                                ExprTypeBound(arg, bound, allow_invalid_concat=False)
                            )
                            # if a command has subcommand typebound, it can handle stringconcat here
                            add_concat_constraint(arg)
                for subCommand, args in stmt.subCommandDict.items():
                    if ArgumentTypeBound.has_need_deref(stmt.cmd.name, subCommand):
                        for arg in args:
                            add_constraint(
                                DeRefConstraint(
                                    arg,
                                    ArgumentTypeBound.need_deref[stmt.cmd.name][subCommand],
                                )
                            )

        except CMakeError as err:
            if stmt.dir not in issues:
                issues[stmt.dir] = []
            issues[stmt.dir].append(err)


    return constraints_map
