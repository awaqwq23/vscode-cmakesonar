from cmakesonar.models import *
from cmakesonar.utils import *
from cmakesonar.common import typing
import re
import os
import time


# region Top Level

DEBUG : bool = False  # Set to True to enable debug output

def analyze_types(
    control_flow_graph: ControlFlowGraph,
    constraints_map: dict[ProgramNode, list[Constraint]],
    *,
    issues: dict[str, list[Issue]],
):
    context = _TypeAnalysisContext(control_flow_graph, constraints_map)

    changed = True
    # Timebox the fixed-point iteration to at most 5 minutes
    _iteration_start_ts = time.time()
    _iteration_times = 1

    context.begin_iteration()
    for pnode in control_flow_graph.iter_dfs_pnodes():
        # Merge predecessor types
        in_var_types = context.merge_pred_types(pnode)

        context.enter_pnode(pnode, in_var_types)
        context.process_pnode()
        context.exit_pnode()

    # Naive fixed point algorithm
    while True:
        if context.worklist:
            _iteration_times += 1
            if DEBUG:
                # DEBUG
                print_styled(
                    "=" * 20 + " Type inference iteration started " + "=" * 20,
                    "bold",
                    "bright_magenta",
                )
                print()


            visit: set[ProgramNode] = set()

            for pnode in context.worklist:
                for succ in pnode.successors:
                    if succ not in visit:
                        visit.add(succ)

            context.begin_iteration()
            for pnode in visit:
                # Merge predecessor types
                in_var_types = context.merge_pred_types(pnode)

                context.enter_pnode(pnode, in_var_types)
                context.process_pnode()
                context.exit_pnode()

            # Set undefined type for each variable at the entry
            # for path, vars in context.variables.items():
            #     for var in vars:
            #         if re.match(r"^CMAKE(_[A-Z]+)+$", var.name):
            #             # Skip built-in variables
            #             continue
            #         context.add_constraint(
            #             VarTypeAssign(VarRef(LiteralValue(var.name)), UndefinedType()),
            #             at=control_flow_graph.entry_pnode,
            #         )

            # Traverse the program nodes in depth-first order
            

            # Check if changed
            
            # if time.time() - _iteration_start_ts > 300 and _iteration_times >= 10:
            #     print("Break for time or iteration limit reached.")
            #     break
            if time.time() - _iteration_start_ts > 150 or _iteration_times >= 50:
                print("Break for time or iteration limit reached.")
                break
        else:
            break

    print(f"Total runtime {_iteration_times} and time {time.time() - _iteration_start_ts} seconds.")
    print()
    
    for path, _issues in context.issues.items():
        if path not in issues:
            issues[path] = []
        issues[path] += _issues

    # DEBUG
    if DEBUG:
        print_styled("=" * 80, "bright_magenta", "bold")
        print()
        print("Inference results:")
        print()
        sorted_pnodes = sorted(
            list(cn for cn in control_flow_graph.iter_dfs_pnodes() if not cn.is_pseudo),
            key=lambda cn: cn.cmd.index,
        )
        _sorted_pnodes = sorted_pnodes.copy()
        sorted_pnodes.clear()
        for pnode in _sorted_pnodes:
            sorted_pnodes.append(pnode)
            for succ in pnode.successors:
                if succ not in _sorted_pnodes and succ not in sorted_pnodes:
                    sorted_pnodes.append(succ)
        for pnode in sorted_pnodes:
            print(
                "Program node:",
                styled(pnode, "bright_yellow", "bold"),
            )
            in_var_types = context.in_var_types_map.get(pnode, {})
            out_var_types = context.out_var_types_map.get(pnode, {})
            # var_type_updates: dict[str, dict[Variable, Type]] = {}
            # for path, map in context.var_type_updates.items():
            #     for var_name, var_type in map.items():
            #         if var_name not in in_var_types or var_type != in_var_types[path][var_name]:
            #             var_type_updates[path][var_name] = var_type
            print("In variable types:")
            for path, var in sorted(in_var_types.items(), key=lambda i: str(i[0])):
                for var_name, var_type in sorted(var.items(), key=lambda i: str(i[0])):
                    print(
                        f"  {styled(path, 'white')}: {styled(var_name, 'bright_blue')}: {styled(repr(var_type), 'bright_green')}"
                    )
            # print("Variable type updates:")
            # for path, var in sorted(
            #     var_type_updates.items(),
            #     key=lambda i: str(i[0]),
            # ):
            #     for var_name, var_type in sorted(
            #         var.items(), key=lambda i: str(i[0])
            #     ):
            #         print(
            #             f"  {styled(path, 'white')}: {styled(var_name, 'bright_blue')}: {styled(repr(var_type), 'bright_green')}"
            #         )
            print()
        print("-" * 80)
        print()


# region Context


class _TypeAnalysisContext:
    def __init__(
        self,
        control_flow_graph: ControlFlowGraph,
        constraints_map: dict[ProgramNode, list[Constraint]],
    ):
        self.control_flow_graph = control_flow_graph
        self.initial_constraints_map = constraints_map
        self.in_var_types_map: dict[ProgramNode, dict[str, dict[Variable, Type]]] = {}
        self.out_var_types_map: dict[ProgramNode, dict[str, dict[Variable, Type]]] = {}
        self.issues: dict[str, list[Issue]] = {}
        self.changed: bool = False
        self.constraints_map: dict[ProgramNode, list[Constraint]] = {}
        self.in_var_types: dict[str, dict[Variable, Type]] = {}
        self.out_var_types: dict[str, dict[Variable, Type]] = {}
        self.var_type_updates: dict[str, dict[Variable, Type]] = {}
        self.variables: dict[str, set[Variable]] = {}
        self._pnode = None
        self._cmd = None

        self.worklist : set[ProgramNode] = set()

    @property
    def pnode(self) -> ProgramNode:
        assert self._pnode
        return self._pnode

    @property
    def cmd(self) -> Command:
        assert self._cmd
        return self._cmd

    # region Helpers

    def begin_iteration(self):
        self.changed = False
        self.worklist.clear()

        # Reset to initial constraints
        self.constraints_map.clear()
        for cmd, constraints in self.initial_constraints_map.items():
            self.constraints_map[cmd] = constraints.copy()

    def enter_pnode(
        self, pnode: ProgramNode, in_var_types: dict[str, dict[Variable, Type]]
    ):
        self._pnode = pnode
        if not pnode.is_pseudo:
            self._cmd = pnode.cmd
        self.in_var_types = in_var_types
        self.out_var_types.clear()
        self.var_type_updates.clear()

        # DEBUG
        if DEBUG:
            print(
                "Processing program node:",
                styled(self.pnode, "bright_yellow", "bold"),
            )

        # Update in variable types map if changed
        if self.in_var_types != self.in_var_types_map.get(self.pnode, {}):
            self.in_var_types_map[self.pnode] = self.in_var_types.copy()

    def exit_pnode(self):
        # 合并两级dict
        self.out_var_types = {}
        for path, var_map in self.in_var_types.items():
            self.out_var_types[path] = var_map.copy()
        for path, var_map in self.var_type_updates.items():
            if path not in self.out_var_types:
                self.out_var_types[path] = {}
            self.out_var_types[path].update(var_map)

        # Update out variable types map and variable set if changed
        if self.out_var_types != self.out_var_types_map.get(self.pnode, {}):
            # self.out_var_types_map[self.pnode] = self.out_var_types.copy()
            # for path, var_type in self.out_var_types.items():
            #     if path not in self.variables:
            #         self.variables[path] = set()
            #     self.variables[path] = self.variables[path].union(var_type.keys())
            self.worklist.add(self.pnode)
            self.out_var_types_map[self.pnode] = self.out_var_types.copy()

        # DEBUG
        if DEBUG:
            print_styled("*** Program node processing finished ***", "dim")
            print("Out variable types:")
            for path, var in sorted(
                self.out_var_types.items(), key=lambda i: str(i[0])
            ):
                for var_name, var_type in sorted(var.items(), key=lambda i: str(i[0])):
                    print(
                        f"  {styled(path,'white')}: {styled(var_name, 'bright_blue')}: {styled(repr(var_type), 'bright_green')}"
                    )
            print()

    def emit_issue(self, issue: Issue):
        dir = self._pnode.stmt.dir if self._pnode else "default"
        if dir not in self.issues:
            self.issues[dir] = []
        self.issues[dir].append(issue)
        return issue

    def type_error(
        self,
        message: str = "",
        span: Span | None = None,
        *,
        inner_error: CMakeError | None = None,
    ):
        return CMakeTypeError(message, span or self.cmd.span, inner_error=inner_error)

    def emit_warning(
        self,
        message: str = "",
        span: Span | None = None,
        *,
        inner_warning: CMakeWarning | None = None,
    ):
        return self.emit_issue(
            CMakeWarning(message, span or self.cmd.span, inner_warning=inner_warning)
        )

    def emit_type_error(
        self,
        message: str = "",
        span: Span | None = None,
        *,
        inner_error: CMakeError | None = None,
    ):
        return self.emit_issue(
            self.type_error(message, span or self.cmd.span, inner_error=inner_error)
        )

    def add_constraint(
        self, constraint: Constraint, /, *, at: ProgramNode | None = None
    ):
        if at is None:
            at = self.pnode
        lst = self.constraints_map.setdefault(at, [])
        if constraint in lst:
            return
        # 找到第一个 PathConstraint 或 ExprTypeBound 的索引
        insert_idx = 0
        for i, con in enumerate(lst):
            if isinstance(con, (PathConstraint, ExprTypeBound)):
                insert_idx = i
                break
            insert_idx = i + 1
        lst.insert(insert_idx, constraint)
        self.constraints_map[at] = lst
        self.changed = True
    
    def lookup_var(self, var_ref: VarRef, /, *, at: ProgramNode | None = None):
        path = at.stmt.dir if at else None
        if at is None:
            at = self.pnode

        if isinstance(var_ref.name_expr, LiteralValue):
            var_name = var_ref.name_expr.value
            var = Variable(var_name)
            if is_cmake_absolute_path_var(var_name):
                return PathType.absolute(trailing_slash_flag=FlagParam.FALSE)
            elif is_cmake_relative_path_var(var_name):
                return PathType.relative(trailing_slash_flag=FlagParam.FALSE)
            else:
                if path:
                    while True:
                        if var in self.in_var_types_map.get(at, {}).get(path, {}):
                            return self.in_var_types_map[at][path][var]
                        else:
                            parent = os.path.dirname(path)
                            if parent == path:
                                break
                            path = parent
                else:
                    return UnknownType()
            return UnknownType()
        else:
            return UnknownType()

    def lookup_var_type(self, var_ref: VarRef, /, *, at: ProgramNode | None = None):
        path = at.stmt.dir if at else None
        if at is None:
            at = self.pnode
        l_pattern = r'.*(num|name|number|version|suffix|NAME|NUM|NUMBER|VERSION|SUFFIX).*'
        r_pattern = r'.*(num|name|number|version|prefix|NAME|NUM|NUMBER|VERSION|prefix).*'
        if isinstance(var_ref.name_expr, LiteralValue):
            var_name = var_ref.name_expr.value
            var = Variable(var_name)
            if is_cmake_absolute_path_var(var_name):
                return PathType.absolute(trailing_slash_flag=FlagParam.FALSE)
            elif is_cmake_relative_path_var(var_name):
                return PathType.relative(trailing_slash_flag=FlagParam.FALSE)
            else:
                if path:
                    while True:
                        if var in self.in_var_types_map.get(at, {}).get(path, {}):
                            return self.in_var_types_map[at][path][var]
                        else:
                            parent = os.path.dirname(path)
                            if parent == path:
                                break
                            path = parent
                else:
                    return UnknownType()
             # handle some var like PROJECT_NAME
            if re.match(l_pattern, var_name) or re.match(r_pattern, var_name):
                return StringType(leading_slash_flag=FlagParam.ANY,trailing_slash_flag=FlagParam.ANY)
            
            return UnknownType()
        else:
            return UnknownType()

    def merge_pred_types(self, pnode: ProgramNode):
        merged_pred_types: dict[str, dict[Variable, Type]] = {}
        for pred in pnode.predecessors:
            pred_var_types = self.out_var_types_map.get(pred, {})
            for path, pred_var_types_path in pred_var_types.items():
                for var, pred_type in pred_var_types_path.items():
                    if path not in merged_pred_types:
                        merged_pred_types[path] = {}
                    merged_pred_types[path][var] = Type.join(
                        merged_pred_types.get(path, {}).get(var, Bottom()), pred_type
                    )
        return merged_pred_types

    def update_out_var_type(self, var_ref: VarRef, type_: Type, path: str):
        if isinstance(var_ref.name_expr, LiteralValue):
            var = Variable(var_ref.name_expr.value)
        else:
            # TODO Alias analysis
            return

        if self.var_type_updates.get(path, {}).get(var, None) != type_:
            # if type is string and var_ref is already path, form a path with string flags
            if (
                isinstance(type_, StringType)
                and var in self.var_type_updates
                and isinstance(self.var_type_updates[path][var], PathType)
            ):
                type_ = PathType(
                    leading_slash_flag=type_.leading_slash_flag,
                    trailing_slash_flag=type_.trailing_slash_flag,
                )
            if path not in self.var_type_updates:
                self.var_type_updates[path] = {}
            self.var_type_updates[path][var] = type_

    # region CmdProc

    def process_pnode(self):
        # DEBUG
        if DEBUG:
            print("In variable types:")
            for path, var in sorted(self.in_var_types.items(), key=lambda i: str(i[0])):
                for var_name, var_type in sorted(var.items(), key=lambda i: str(i[0])):
                    print(
                        f"  {styled(path,'white')}: {styled(var_name, 'bright_blue')}: {styled(repr(var_type), 'bright_green')}"
                    )

        outer_issues = self.issues.copy()

        self.changed = True

        while self.changed:
            # DEBUG
            if DEBUG:
                print_styled("*** Constraint processing iteration started ***", "dim")

            self.changed = False
            self.issues.clear()

            constraints = self.constraints_map.get(self.pnode, []).copy()

            # Process constraints
            for con in constraints:
                # DEBUG
                if DEBUG:
                    print(f"Processing constraint:\n  {styled(con, "cyan")}")

                if isinstance(con, VarTypeBound):
                    err_msg_fn = con.err_msg_fn or (
                        lambda found_type, required_type: f"Required type '{required_type}', found '{found_type}' : Type Mismatch"
                    )
                    existing_type = self.lookup_var_type(con.var_ref, at=self.pnode)

                    # Check if the constraint can be satisfied
                    if not existing_type.is_compatible_with(con.bound):
                        self.emit_type_error(
                            err_msg_fn(existing_type, con.bound),
                            con.var_ref.name_expr.span,
                        )

                if isinstance(con, VarTypeAssign):
                    pattern = r'.*(num|name|number|version|suffix|NAME|NUM|NUMBER|VERSION|SUFFIX).*'
                    if isinstance(con.var_ref.name_expr, LiteralValue):
                        if re.match(pattern, con.var_ref.name_expr.value) and isinstance(con.type, StringType):
                            self.update_out_var_type(con.var_ref, StringType(), self.pnode.stmt.dir)
                        else:
                            self.update_out_var_type(con.var_ref, con.type, self.pnode.stmt.dir)
                    else:
                        # TODO pointer analysis
                        self.update_out_var_type(con.var_ref, con.type, self.pnode.stmt.dir)

                elif isinstance(con, VarAssign):
                    lval_original_type = self.lookup_var_type(con.lval, at=self.pnode)
                    rval_type = self.infer_expr_type(con.rval)

                    if (
                        isinstance(lval_original_type, UndefinedType)
                        and con.rval.is_undefined_value
                    ):
                        span = con.lval.name_expr.span or self.cmd.span
                        self.emit_issue(
                            CMakeWarning(
                                f"Attempting to unset undefined variable '{con.lval.name_expr}'",
                                self.cmd.span.with_inner_spans(span),
                            )
                        )

                    # Constrain the variable type after current node
                    if con.is_potential:
                        self.add_constraint(
                            VarTypeAssign(
                                con.lval, Type.join(lval_original_type, rval_type)
                            ),
                        )
                    else:
                        self.add_constraint(
                            VarTypeAssign(con.lval, rval_type),
                        )

                elif isinstance(con, ExprTypeBound):
                    type = self.infer_expr_type(
                        con.expr,
                        bound=con.bound,
                        allow_invalid_concat=con.allow_invalid_concat,
                    )

                    # if isinstance(type, UndefinedType) or isinstance(type, UnknownType):
                    #     if isinstance(con.expr, Argument) and isinstance(con.expr.expr, VarExpansion):
                    #         self.add_constraint(
                    #             VarTypeAssign(VarRef(con.expr.expr.var_name_expr), con.bound),
                    #         )

                elif isinstance(con, ListAddElems):
                    list_type = self.infer_expr_type(
                        VarExpansion(con.list_var_ref.name_expr), bound=ListType()
                    )
                    elems_type = self.infer_expr_type(
                        con.elements_expr, bound=ListType(), allow_null_arg_list=True
                    )
                    if not isinstance(list_type, Bottom) and not isinstance(
                        elems_type, Bottom
                    ):
                        self.add_constraint(
                            VarTypeAssign(
                                con.list_var_ref,
                                ListType(
                                    Type.join(
                                        (
                                            list_type.element_type
                                            if isinstance(list_type, ListType)
                                            else UnknownType()
                                        ),
                                        (
                                            elems_type.element_type
                                            if isinstance(elems_type, ListType)
                                            else UnknownType()
                                        ),
                                    )
                                ),
                            )
                        )

                elif isinstance(con, GetListElem):
                    list_type = self.infer_expr_type(
                        con.list_expr,
                        bound=ListType(),
                        err_msg_fn=lambda found_type, required_type: f"Type '{found_type}' is not iterable : Type Mismatch",
                        allow_null_arg_list=True,
                    )
                    if not isinstance(list_type, Bottom):
                        elem_type = (
                            list_type.element_type
                            if isinstance(list_type, ListType)
                            else UnknownType()
                        )
                        self.add_constraint(
                            VarTypeAssign(con.elem_var_ref, elem_type),
                            at=self.control_flow_graph.stmt_pnode_map[
                                con.elem_assign_stmt
                            ],
                        )

                elif isinstance(con, VarRestore):
                    self.add_constraint(
                        VarTypeAssign(
                            con.var_ref,
                            self.lookup_var_type(
                                con.var_ref,
                                at=self.control_flow_graph.stmt_pnode_map[
                                    con.before_stmt
                                ],
                            ),
                        ),
                    )

                elif isinstance(con, VarConcat):
                    left_type = (
                        self.infer_expr_type(
                            con.left_concat,
                            bound=Top(),
                            err_msg_fn=lambda found_type, required_type: f"Type '{found_type}' is not concatenatable with type '{required_type}' : Type Mismatch",
                            allow_invalid_concat=True,
                        )
                        if con.left_concat
                        else None
                    )
                    right_type = (
                        self.infer_expr_type(
                            con.right_concat,
                            bound=Top(),
                            err_msg_fn=lambda found_type, required_type: f"Type '{found_type}' is not concatenatable with type '{required_type}' : Type Mismatch",
                            allow_invalid_concat=True,
                        )
                        if con.right_concat
                        else None
                    )
                    type_tmp = self.lookup_var_type(con.var_ref, at=self.pnode)
                    if (isinstance(left_type, ListType)
                        or isinstance(right_type, ListType)
                        or isinstance(type_tmp,ListType)
                        or (isinstance(type_tmp, UnionType) and type_tmp.hasList())):
                        pass
                    elif left_type or right_type:
                        listParam: list[FlagParam] = []
                        if isinstance(left_type, StringType):
                            listParam.append(
                                FlagParam.negate(left_type.trailing_slash_flag)
                            )
                        else:
                            listParam.append(FlagParam.ANY)
                        if isinstance(right_type, StringType):
                            listParam.append(
                                FlagParam.negate(right_type.leading_slash_flag)
                            )
                        else:
                            listParam.append(FlagParam.ANY)
                        mergeBound = StringType.from_flags(listParam)
                        if (
                            self.lookup_var_type(con.var_ref, at=self.pnode)
                            == UndefinedType()
                            or self.lookup_var_type(con.var_ref, at=self.pnode)
                            == UnknownType()
                        ):
                            # GUESS a type for unknown variable
                            self.add_constraint(
                                VarTypeAssign(con.var_ref, mergeBound),
                            )
                        else:
                            self.add_constraint(
                                VarTypeBound(con.var_ref, mergeBound),
                            )
                # elif isinstance(con, SubPathConstructionConstraint):
                #     search_string_type = self.infer_expr_type(
                #         con.search_string_expr,
                #         bound=Top(),
                #     )
                #     replace_string_type = self.infer_expr_type(
                #         con.replace_string_expr,
                #         bound=Top(),
                #     )
                #     input_string_type = self.infer_expr_type(
                #         con.input_string,
                #         bound=Top(),
                #     )
                #     # all must be absolute
                #     if (
                #         isinstance(search_string_type, PathType | StringType)
                #         and search_string_type.leading_slash_flag == FlagParam.TRUE
                #         and isinstance(input_string_type, PathType | StringType)
                #         and input_string_type.leading_slash_flag == FlagParam.TRUE
                #         and isinstance(replace_string_type, PathType | StringType | EmptyType)
                #     ):
                #         leading_slash_flag = FlagParam.FALSE
                #         if (
                #             isinstance(replace_string_type, PathType | StringType)
                #             and replace_string_type.leading_slash_flag == FlagParam.TRUE
                #         ):
                #             leading_slash_flag = replace_string_type.leading_slash_flag
                #         elif isinstance(replace_string_type, EmptyType):
                #             leading_slash_flag = FlagParam.negate(search_string_type.trailing_slash_flag)
                #         result_type = PathType(
                #             leading_slash_flag=leading_slash_flag,
                #             trailing_slash_flag=input_string_type.trailing_slash_flag,
                #         )
                #         # if isinstance(replace_string_type, PathType | StringType):
                #         #     if replace_string_type.trailing_slash_flag != search_string_type.trailing_slash_flag:
                #         #         self.emit_type_error(
                #         #             f"Replace string type's trailing slash flag '{replace_string_type.trailing_slash_flag}' conflicts with search string type's trailing slash flag '{search_string_type.trailing_slash_flag}'",
                #         #             con.replace_string_expr.span,
                #         #         )
                #         self.add_constraint(
                #             VarTypeAssign(
                #                 VarRef(con.output_var_name_expr),
                #                 result_type
                #             )
                #         )
                elif isinstance(con, PathConstraint):
                    self.lift_to_PathType(con.path_var_ref, self.pnode.stmt.dir)
                elif isinstance(con, DeRefConstraint):
                    if isinstance(con.expr, Argument):
                        # if con.need_deref == DeRefType.NEED_OR_CONST:
                        #     if isinstance(con.expr.expr, LiteralValue):
                        #         if self.lookup_var(VarRef(con.expr.expr), at=self.pnode) != UndefinedType():
                        #             self.emit_type_error(
                        #                 f"This var is already defined as a variable",
                        #                 con.expr.span,
                        #             )
                        if con.need_deref == DeRefType.VAR:
                            if not isinstance(con.expr.expr, LiteralValue) and not isinstance(con.expr.expr, StringConcat):
                                if isinstance(con.expr.expr, VarExpansion) and isinstance(con.expr.expr.var_name_expr, LiteralValue):
                                    if not re.match(r'.*(name|NAME).*', con.expr.expr.var_name_expr.value):
                                        self.emit_type_error("Expr tend to be a not derefed variable : Type Mismatch", con.expr.span)
                                else:
                                    self.emit_type_error("Expr tend to be a not derefed variable : Type Mismatch", con.expr.span)
                # DEBUG
                if DEBUG:
                    print("Variable type updates:")
                    for path, var in sorted(
                        self.var_type_updates.items(), key=lambda i: str(i[0])
                    ):
                        for var_name, var_type in sorted(
                            var.items(), key=lambda i: str(i[0])
                        ):
                            print(
                                f"  {styled(path, 'white')}: {styled(var_name, 'bright_blue')}: {styled(repr(var_type), 'bright_green')}"
                            )

        for path, _issues in outer_issues.items():
            if path not in self.issues:
                self.issues[path] = []
            self.issues[path] += _issues

    # region ExprInfer

    def infer_expr_type(
        self,
        expr: Expression,
        *,
        bound: Type | None = None,
        err_msg_fn: typing.Callable[[Type, Type], str] | None = None,
        in_list: bool = False,
        allow_null_arg_list: bool = False,
        allow_invalid_concat: bool = False,
    ) -> Type:
        """Infer the type of an expression based on current variable types and its constraints."""
        lcl : bool = False
        rcl : bool = False
        if bound is None:
            bound = Top()
        if err_msg_fn is None:
            err_msg_fn = (
                lambda found_type, required_type: f"Required type '{required_type.to_string(exact=True)}', found '{found_type.to_string(exact=True)}' : Type Mismatch"
            )

        result_type = bound

        if isinstance(expr, ErrorExpression):
            result_type = ErrorType()

        elif isinstance(expr, UnknownValue):
            result_type = expr.type

        elif isinstance(expr, UndefinedValue):
            result_type = UndefinedType()

        elif isinstance(expr, LiteralValue):
            if expr.value == "":
                result_type = EmptyType()
            else:
                leading_slash = expr.value.startswith("/") or expr.value.startswith("\\")
                trailing_slash = expr.value.endswith("/") or expr.value.endswith("\\")
                result_type = StringType.from_flags(
                    (FlagParam.TRUE if b else FlagParam.FALSE)
                    for b in (leading_slash, trailing_slash)
                )
                if re.match(r'^[\._=\-":;,\s].*', expr.value):
                    result_type.leading_slash_flag = FlagParam.ANY
                if re.match(r'.*[\._=\-":;,\s]$', expr.value) or re.match(r'.*\-[a-zA-Z]$', expr.value):
                    result_type.trailing_slash_flag = FlagParam.ANY
                if re.match(r'^//.*', expr.value) or re.match(r'.*//$', expr.value):
                    self.emit_type_error(
                    f"Redundant Slash in path construction'{expr.value}' : Invalid Operation",
                    (
                        expr.span.with_inner_spans(expr.span)
                        if expr.span and expr.span
                        else expr.span or expr.span
                    ),
                )
                if expr.value.startswith(" "):
                    lcl = True
                if expr.value.endswith(" "):
                    rcl = True

        elif isinstance(expr, VarExpansion):
            self.infer_expr_type(expr.var_name_expr, bound=RefType())

            var_ref = VarRef(expr.var_name_expr)
            var_type = self.lookup_var_type(var_ref, at=self.pnode)

            if isinstance(var_type, UndefinedType):
                self.emit_warning(
                    f"Reference to undefined variable '{expr.var_name_expr}'",
                    (
                        expr.span.with_inner_spans(expr.var_name_expr.span)
                        if expr.span and expr.var_name_expr.span
                        else expr.var_name_expr.span or expr.span
                    ),
                )

            elif not isinstance(var_type, Top) and UndefinedType().is_subtype_of(
                var_type
            ):
                self.emit_warning(
                    f"Reference to possibly undefined variable '{expr.var_name_expr}'",
                    (
                        expr.span.with_inner_spans(expr.var_name_expr.span)
                        if expr.span and expr.var_name_expr.span
                        else expr.var_name_expr.span or expr.span
                    ),
                )

            result_type = var_type

        elif isinstance(expr, StringConcat):
            operand_bound = Top() # TODO if allow_invalid_concat else StringType()

            def get_string_concat_type(
                left_type: Type | None, right_type: Type
            ) -> Type:
                if left_type is None:
                    return right_type
                elif isinstance(left_type, ErrorType) or isinstance(
                    right_type, ErrorType
                ):
                    return ErrorType()
                elif isinstance(right_type, UnionType):
                    return Type.join(
                        *(
                            get_string_concat_type(left_type, t2)
                            for t2 in right_type.types
                        )
                    )
                elif isinstance(left_type, UnionType):
                    return Type.join(
                        *(
                            get_string_concat_type(t1, right_type)
                            for t1 in left_type.types
                        )
                    )
                elif isinstance(left_type, Bottom) or isinstance(
                    right_type, Bottom
                ):
                    return Bottom()
                elif isinstance(left_type, EmptyType):
                    return right_type
                elif isinstance(right_type, EmptyType):
                    return left_type
                elif isinstance(left_type, UnknownType) and isinstance(
                    right_type, UnknownType
                ):
                    return StringType()
                elif isinstance(left_type, ListType) and isinstance(left_type.element_type, Bottom):
                    return right_type
                elif isinstance(right_type, ListType) and isinstance(right_type.element_type, Bottom):
                    return left_type
                elif isinstance(left_type, ListType) and isinstance(right_type, StringType) and right_type.lcl:
                    return left_type
                elif isinstance(right_type, ListType) and isinstance(left_type, StringType) and left_type.rcl:
                    return right_type
                elif (
                    (isinstance(left_type, PathType) and 
                    (left_type.trailing_slash_flag == FlagParam.UNION or left_type.leading_slash_flag == FlagParam.UNION))
                    or 
                    (isinstance(right_type, PathType) and
                    (right_type.leading_slash_flag == FlagParam.UNION or right_type.trailing_slash_flag == FlagParam.UNION))
                    ):
                        self.emit_type_error(
                                "Path construction error in certain configuration (Union) : Invalid Operation", expr.span
                            )
                        return PathType()
                elif (
                    isinstance(left_type, StringType | PathType | UnknownType)
                    and isinstance(right_type, PathType)
                    and right_type.absolute_flag == FlagParam.TRUE
                ):
                    if isinstance(left_type,UnknownType) or isinstance(left_type, StringType | PathType) and left_type.trailing_slash_flag != FlagParam.ANY:
                        pass
                        # if not allow_invalid_concat:
                        #     self.emit_type_error(
                        #         "Cannot concatenate absolute path after string", expr.span
                        #     )
                    if (isinstance(left_type, StringType) or isinstance(left_type,PathType)) and left_type.trailing_slash_flag == FlagParam.TRUE and not allow_invalid_concat:   
                        self.emit_type_error(
                            "Path construction error in certain configuration (Union) : Invalid Operation", expr.span
                        ) 
                    if isinstance(left_type, PathType):
                        return PathType(
                            absolute_flag=left_type.absolute_flag,
                            relative_flag=left_type.relative_flag,
                            trailing_slash_flag=(
                                FlagParam.ANY
                                if isinstance(right_type, UnknownType)
                                else right_type.trailing_slash_flag
                            ),
                            leading_slash_flag=left_type.leading_slash_flag,
                        )
                    elif isinstance(right_type, PathType):
                        return PathType(
                            leading_slash_flag=(
                                FlagParam.ANY
                                if isinstance(left_type, UnknownType)
                                else left_type.leading_slash_flag
                            ),
                            trailing_slash_flag=right_type.trailing_slash_flag,
                        )
                    else:
                        return StringType(
                            leading_slash_flag=(
                                None
                                if isinstance(left_type, UnknownType)
                                else left_type.leading_slash_flag
                            ),
                            trailing_slash_flag=right_type.trailing_slash_flag,
                        )
                elif (
                    isinstance(left_type, StringType | PathType | UnknownType)
                    and isinstance(right_type, StringType | PathType | UnknownType)
                    and (
                        isinstance(left_type, PathType)
                        or isinstance(right_type, PathType)
                    )
                ):
                    if (
                        not allow_invalid_concat
                        and (isinstance(left_type, PathType) or isinstance(left_type, StringType))
                        and left_type.trailing_slash_flag
                        in (FlagParam.FALSE, FlagParam.UNION)
                        and (isinstance(right_type, PathType) or isinstance(right_type, StringType))
                        and right_type.leading_slash_flag
                        in (FlagParam.FALSE, FlagParam.UNION)
                        and (isinstance(left_type, PathType) or isinstance(right_type, PathType))
                    ):
                        self.emit_type_error(
                            "Missing slash between path prefix and relative path : Invalid Operation",
                            expr.span,
                        )
                    if (
                        not allow_invalid_concat
                        and not isinstance(left_type, UnknownType)
                        and left_type.trailing_slash_flag
                        in (FlagParam.TRUE, FlagParam.UNION)
                        and not isinstance(right_type, UnknownType)
                        and right_type.leading_slash_flag
                        in (FlagParam.TRUE, FlagParam.UNION)
                    ):
                        self.emit_type_error(
                            "Redundant slash in path construction : Invalid Operation", expr.span
                        )
                    if isinstance(left_type, PathType):
                        return PathType(
                            absolute_flag=left_type.absolute_flag,
                            relative_flag=left_type.relative_flag,
                            leading_slash_flag=left_type.leading_slash_flag,
                            trailing_slash_flag=(
                                FlagParam.ANY
                                if isinstance(right_type, UnknownType)
                                else right_type.trailing_slash_flag
                            ),
                        )
                    else:
                        return PathType(
                            leading_slash_flag=(
                                FlagParam.ANY
                                if isinstance(left_type, UnknownType)
                                else left_type.leading_slash_flag
                            ),
                            trailing_slash_flag=(
                                FlagParam.ANY
                                if isinstance(right_type, UnknownType)
                                else right_type.trailing_slash_flag
                            ),
                        )
                elif isinstance(left_type, StringType | UnknownType) and isinstance(
                    right_type, StringType | UnknownType
                ):
                    return StringType(
                        leading_slash_flag=(
                            FlagParam.ANY
                            if isinstance(left_type, UnknownType)
                            else left_type.leading_slash_flag
                        ),
                        trailing_slash_flag=(
                            FlagParam.ANY
                            if isinstance(right_type, UnknownType)
                            else right_type.trailing_slash_flag
                        ),
                    )
                else:
                    # Non-string concatenation is invalid
                    if allow_invalid_concat:
                        return StringType()
                    else:
                        self.emit_type_error(
                            f"Type '{left_type}' is not concatenatable with type '{right_type}' : Type Mismatch",
                            expr.span,
                        )
                        return ErrorType()

            result_type = None

            for operand in expr.operands:
                operand_type = self.infer_expr_type(
                    operand,
                    bound=operand_bound,
                    err_msg_fn=lambda found_type, required_type: f"Invalid type '{found_type}' in concatenation : Type Mismatch",
                    allow_invalid_concat=allow_invalid_concat,
                )

                result_type = get_string_concat_type(result_type, operand_type)

            assert result_type is not None

        elif isinstance(expr, ExprList) and expr.elements == []:
            result_type = StringType(leading_slash_flag=FlagParam.ANY,trailing_slash_flag=FlagParam.ANY )

        elif isinstance(expr, ExprList):
            # if all of element in exprlist is '', set it to string(any)
            if all(isinstance(elem, LiteralValue) and elem.value == '' for elem in expr.elements):
                result_type = StringType(leading_slash_flag=FlagParam.ANY, trailing_slash_flag=FlagParam.ANY)
                elem_bound = Top()
            else:   
                list_bound = Type.meet(bound, ListType())
                if isinstance(list_bound, Bottom):
                    list_bound = ListType()
                elem_bound = (
                    list_bound.element_type
                    if isinstance(list_bound, ListType)
                    else Top()
                )

            result_elem_type = None

            for elem in expr.elements:
                elem_type = self.infer_expr_type(
                    elem,
                    bound=elem_bound,
                    in_list=True,
                    allow_invalid_concat=allow_invalid_concat,
                )
                if result_elem_type is None:
                    result_elem_type = elem_type
                elif isinstance(elem_type, Bottom):
                    result_elem_type = Bottom()
                    break
                elif isinstance(result_elem_type, NullArgType):
                    result_elem_type = elem_type
                elif isinstance(elem_type, NullArgType):
                    pass
                else:
                    result_elem_type = Type.join(result_elem_type, elem_type)

            if result_elem_type is None:
                result_elem_type = Bottom()
            if allow_null_arg_list and isinstance(result_elem_type, NullArgType):
                result_elem_type = Bottom()
            result_type = ListType(result_elem_type)

        elif isinstance(expr, Argument):

            def get_expanded_arg_type(type_: Type) -> Type:
                if isinstance(type_, UnionType):
                    # Recursively handle union type
                    return Type.join(*(get_expanded_arg_type(t) for t in type_.types))
                elif isinstance(type_, ListType):
                    # Expand list argument
                    return type_.element_type
                else:
                    return type_

            def subtract_empty_type_from(type_: Type, /) -> Type:
                if isinstance(type_, UnionType):
                    # Subtract empty type from component types
                    if all(isinstance(t, EmptyType) for t in type_.types):
                        return NullArgType()
                    else:
                        return Type.join(
                            *(
                                subtract_empty_type_from(t)
                                for t in type_.types
                                if not isinstance(t, EmptyType)
                            )
                        )
                elif isinstance(type_, EmptyType):
                    return NullArgType()
                else:
                    return type_

            result_type = self.infer_expr_type(
                expr.expr, bound=bound, allow_invalid_concat=allow_invalid_concat
            )

            if not expr.quoted or (in_list and expr.should_store):
                # Expand lists in an unquoted or should-store argument in a list
                result_type = get_expanded_arg_type(result_type)

                if not expr.quoted:
                    # Subtract empty type from the expanded unquoted argument (because empty unquoted arguments will not count)
                    result_type = subtract_empty_type_from(result_type)

        elif isinstance(expr, ListConcat):

            def get_list_concat_type(left_type: Type | None, right_type: Type) -> Type:
                if left_type is not None:
                    left_type = Type.try_convert(left_type, ListType()) or left_type
                right_type = Type.try_convert(right_type, ListType()) or right_type
                if isinstance(right_type, UnionType):
                    return Type.join(
                        *(
                            get_list_concat_type(left_type, t2)
                            for t2 in right_type.types
                        )
                    )
                elif isinstance(left_type, UnionType):
                    return Type.join(
                        *(
                            get_list_concat_type(t1, right_type)
                            for t1 in left_type.types
                        )
                    )
                elif isinstance(left_type, Bottom) or isinstance(
                    right_type, Bottom
                ):
                    return Bottom()
                elif isinstance(left_type, ListType) and isinstance(
                    right_type, ListType
                ):
                    return ListType(
                        Type.join(left_type.element_type, right_type.element_type)
                    )
                elif isinstance(left_type, ListType):
                    return ListType(Type.join(left_type.element_type, right_type))
                elif left_type is None and isinstance(right_type, ListType):
                    return right_type
                elif left_type is None:
                    return ListType(right_type)
                elif isinstance(right_type, ListType):
                    return ListType(Type.join(left_type, right_type.element_type))
                else:
                    return ListType(Type.join(left_type, right_type))

            result_type = None

            for operand in expr.operands:
                operand_type = self.infer_expr_type(
                    operand, allow_invalid_concat=allow_invalid_concat
                )
                if expr.omit_empty_operands and isinstance(operand_type, EmptyType):
                    continue

                result_type = get_list_concat_type(result_type, operand_type)
                
            # TODO temporary fix for NeverType in list concatenation
            if isinstance(result_type, ListType) and isinstance(result_type.element_type, Bottom):
                result_type = StringType()
            if result_type is None:
                # result_type = ListType(NeverType())
                result_type = StringType()

        else:
            assert False, f"Unhandled expression type: {type(expr)}"

        if not isinstance(result_type, ErrorType):
            # Check bound
            if not result_type.is_compatible_with(bound):
                self.emit_type_error(err_msg_fn(result_type, bound), expr.span)
                result_type = ErrorType()

            # Check for null argument list
            if (
                not in_list
                and not allow_null_arg_list
                and not isinstance(result_type, Top)
                and (
                    (
                        not isinstance(result_type, Top)
                        and NullArgType().is_subtype_of(result_type)
                    )
                    or (
                        not ListType(Top()).is_subtype_of(result_type)
                        and ListType(NullArgType()).is_subtype_of(result_type)
                    )
                )
            ):
                self.emit_warning(
                    f"Possible null argument list after expansion",
                    span=expr.span,
                )
                result_type = ErrorType()

        if not isinstance(result_type, ErrorType):
            # Convert the result type to satisfy the bound better
            result_type = result_type.try_convert(bound)
            assert result_type is not None, "Conversion should succeed"

        result_type = result_type.substituted(
            lambda t: isinstance(t, Top | ErrorType), lambda t: UnknownType()
        )
        if isinstance(result_type, StringType) and (lcl or rcl):
            result_type.lcl = lcl
            result_type.rcl = rcl
            lcl = False
            rcl = False
        return result_type

    def lift_to_PathType(self, var_ref: VarRef, path: str):
        var_type = UndefinedType()
        if isinstance(var_ref.name_expr, LiteralValue):
            var = Variable(var_ref.name_expr.value)
            if path in self.var_type_updates and var in self.var_type_updates[path]:
                var_type = self.var_type_updates[path][var]
            else:
                var_type = self.lookup_var_type(var_ref, at=self.pnode)
        if isinstance(var_type, UnknownType):
            self.update_out_var_type(var_ref, PathType(leading_slash_flag=FlagParam.ANY,trailing_slash_flag=FlagParam.ANY), path)
        elif (
            isinstance(var_type, UnionType)
            or isinstance(var_type, ListType)
            or isinstance(var_type, StringType)
        ):
            self.update_out_var_type(
                var_ref,
                var_type.substituted(
                    lambda t: isinstance(t, StringType),
                    lambda t: PathType(
                        leading_slash_flag=t.leading_slash_flag,
                        trailing_slash_flag=t.trailing_slash_flag,
                    ),
                ),
                path,
            )
