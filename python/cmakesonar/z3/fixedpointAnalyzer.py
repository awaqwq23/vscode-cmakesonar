from z3 import *

class FixedpointAnalysis:
    def __init__(self):
        self.fp = Fixedpoint()
        self.fp.set(engine='spacer')

        self.PathFlag = Datatype('PathFlag')
        self.PathPattern = Datatype('PathPattern')
        self.CMakeType = Datatype('CMakeType')
        self.Block = Datatype('Block')
        self.Variable = Datatype('Variable')

        self.declared_vars = {}

        self.PathFlagSub = None
        self.PathPatternSub = None
        self.CMakeTypeSub = None
        self.member_of_union = None
        self.all_members_sub = None
        self.reachable = None
        self.incons = None
        self.curcons = None
        self.outcons = None
        self.join_type = None

        self.reachable = None
        self.incons = None
        self.curcons = None
        self.outcons = None

        self.init_type_def()
        self.register_relations()
        self.declare_subtypes()
        self.test_init_blocks()  # 初始化控制流块
        self.test_init_vars()
        self.declare_cfg_constraints()
        self.test_add_edge()

    # Initialize type definitions
    def init_type_def(self):
        # type definitions
        self.PathFlag.declare('Bot')
        self.PathFlag.declare('S')
        self.PathFlag.declare('NS')
        self.PathFlag.declare('Top')
        self.PathFlag = self.PathFlag.create()

        self.PathPattern = Datatype('PathPattern')
        self.PathPattern.declare('PP', ('left',  self.PathFlag),
                                    ('right', self.PathFlag))
        self.PathPattern = self.PathPattern.create()

        self.CMakeType = Datatype('CMakeType')
        self.CMakeType.declare('Unknown')                         
        self.CMakeType.declare('Int') 
        self.CMakeType.declare('Bool')         
        self.CMakeType.declare('String', ('pp', self.PathPattern))     
        self.CMakeType.declare('Path',   ('pp', self.PathPattern))   
        self.CMakeType.declare('Bottom')                          
        self.CMakeType.declare('Top')                           
        self.CMakeType.declare('Undef')                            
        self.CMakeType.declare('Ref',  ('inner', self.CMakeType))      
        self.CMakeType.declare('List', ('elem',  self.CMakeType))     
        self.CMakeType.declare('Union', ('l', self.CMakeType), ('r', self.CMakeType)) 
        self.CMakeType = self.CMakeType.create()

    # Register relations
    def register_relations(self):
        self.PathFlagSub = Function('PathFlagSub', self.PathFlag, self.PathFlag, BoolSort())
        self.PathPatternSub = Function('PathPatternSub', self.PathPattern, self.PathPattern, BoolSort())
        self.CMakeTypeSub = Function('CMakeTypeSub', self.CMakeType, self.CMakeType, BoolSort())
        self.member_of_union = Function("member_of_union", self.CMakeType, self.CMakeType, BoolSort())
        self.all_members_sub = Function("all_members_sub", self.CMakeType, self.CMakeType, BoolSort())

        self.fp.register_relation(self.PathFlagSub)
        self.fp.register_relation(self.PathPatternSub)
        self.fp.register_relation(self.CMakeTypeSub)
        self.fp.register_relation(self.member_of_union)
        self.fp.register_relation(self.all_members_sub)

    # Declare subtypes and rules
    def declare_subtypes(self):
        # PathFlag
        F1 = Const('F1', self.PathFlag)
        F2 = Const('F2', self.PathFlag)
        F3 = Const('F3', self.PathFlag)
        FS = Const('FS', self.PathFlag)
        P1 = Const('P1', self.PathPattern)
        P2 = Const('P2', self.PathPattern)
        P3 = Const('P3', self.PathPattern)
        PS = Const('PS', self.PathPattern)
        self.fp.rule(self.PathFlagSub(F1, F1))
        self.fp.rule(self.PathFlagSub(self.PathFlag.Bot, F1))
        self.fp.rule(self.PathFlagSub(F1, self.PathFlag.Top))
        self.fp.rule(self.PathPatternSub(P1, P2), And(
            self.PathFlagSub(self.PathPattern.left(P1), self.PathPattern.left(P2)),
            self.PathFlagSub(self.PathPattern.right(P1), self.PathPattern.right(P2))
        ))

        # CMakeType
        T1 = Const('T1', self.CMakeType)
        T2 = Const('T2', self.CMakeType)
        T3 = Const('T3', self.CMakeType)
        S = Const('S', self.CMakeType)
        self.fp.rule(self.CMakeTypeSub(self.CMakeType.Unknown, T1))

        self.fp.rule(self.CMakeTypeSub(T1, T1))
        self.fp.rule(self.CMakeTypeSub(T1, T3), And(self.CMakeTypeSub(T1, T2), self.CMakeTypeSub(T2, T3)))
        self.fp.rule(self.CMakeTypeSub(T1, self.CMakeType.Top))
        self.fp.rule(self.CMakeTypeSub(self.CMakeType.Bottom, T1))

        self.fp.rule(self.CMakeTypeSub(self.CMakeType.Int, self.CMakeType.String(P1)))
        self.fp.rule(self.CMakeTypeSub(self.CMakeType.Bool, self.CMakeType.String(P1)))
        self.fp.rule(self.CMakeTypeSub(self.CMakeType.Path(P1), self.CMakeType.String(P1)))
        self.fp.rule(self.CMakeTypeSub(self.CMakeType.String(P1), self.CMakeType.String(P2)), self.PathPatternSub(P1, P2))
        self.fp.rule(self.CMakeTypeSub(self.CMakeType.Path(P1), self.CMakeType.Path(P2)), self.PathPatternSub(P1, P2))
        self.fp.rule(self.CMakeTypeSub(self.CMakeType.List(T1), self.CMakeType.List(T2)), self.CMakeTypeSub(T1, T2))
        self.fp.rule(self.CMakeTypeSub(self.CMakeType.Ref(T1), self.CMakeType.Ref(T2)), self.CMakeTypeSub(T1, T2))
        # S-Union
        self.fp.rule(self.member_of_union(S, T1), self.CMakeTypeSub(S, T1))
        self.fp.rule(self.member_of_union(S, self.CMakeType.Union(T1, T2)), Or(self.CMakeTypeSub(S, T1), self.member_of_union(S, T2)))
        self.fp.rule(self.all_members_sub(self.CMakeType.Union(T1, T2), S), And(self.CMakeTypeSub(T1, S), self.all_members_sub(T2, S)))
        self.fp.rule(self.all_members_sub(T1, S), self.CMakeTypeSub(T1, S))
        self.fp.rule(self.CMakeTypeSub(S, T1), self.member_of_union(S, T1))
        self.fp.rule(self.CMakeTypeSub(T1, S), self.all_members_sub(T1, S))
        self.fp.rule(self.CMakeTypeSub(T1, self.CMakeType.List(T1)), Not(T1 == self.CMakeType.List(T2)))
        self.fp.rule(self.CMakeTypeSub(self.CMakeType.String(P1), self.CMakeType.Ref(T2)))

        self.declared_vars.update({
            'F1': F1, 'F2': F2, 'F3': F3, 'FS': FS,
            'P1': P1, 'P2': P2, 'P3': P3, 'PS': PS,
            'T1': T1, 'T2': T2, 'T3': T3, 'S': S
        })

    # Initialize blocks
    def test_init_blocks(self):
        self.Block.declare('Entry')
        self.Block.declare('Assign')
        self.Block.declare('IfCond')
        self.Block.declare('IfThen')
        self.Block.declare('IfElse')
        self.Block.declare('Join')
        self.Block.declare('Exit')
        self.Block = self.Block.create()
    
    # Initialize variables
    def test_init_vars(self):
        self.Variable.declare('VarX')
        self.Variable = self.Variable.create()
    
    # Declare control flow constraints
    def declare_cfg_constraints(self):
        self.reachable = Function('reachable', self.Block, self.Block, BoolSort())
        self.incons = Function('incons', self.Block, self.Variable, self.CMakeType, BoolSort())
        self.curcons = Function('curcons', self.Block, self.Variable, self.CMakeType, BoolSort())
        self.outcons = Function('outcons', self.Block, self.Variable, self.CMakeType, BoolSort())
        self.join_type = Function('join_type', self.CMakeType, self.CMakeType, self.CMakeType, BoolSort())


        self.fp.register_relation(self.reachable)
        self.fp.register_relation(self.incons)
        self.fp.register_relation(self.curcons)
        self.fp.register_relation(self.outcons)
        self.fp.register_relation(self.join_type)

        Block1 = Const('block1', self.Block)
        Block2 = Const('block2', self.Block)
        Block3 = Const('block3', self.Block)
        self.fp.declare_var(Block1, Block2, Block3)
        self.fp.rule(self.reachable(Block1, Block3), And(self.reachable(Block1, Block2), self.reachable(Block2, Block3)))
        self.fp.rule(self.join_type(self.declared_vars['T1'], self.declared_vars['T2'], self.declared_vars['T3']), 
                     And(self.CMakeTypeSub(self.declared_vars['T1'], self.declared_vars['T3']), self.CMakeTypeSub(self.declared_vars['T2'], self.declared_vars['T3'])))

    # Add edges to the control flow graph
    def test_add_edge(self):
        self.fp.rule(self.reachable(self.Block.Entry, self.Block.Assign))
        self.fp.rule(self.reachable(self.Block.Assign, self.Block.IfCond))
        self.fp.rule(self.reachable(self.Block.IfCond, self.Block.IfThen))
        self.fp.rule(self.reachable(self.Block.IfCond, self.Block.IfElse))
        self.fp.rule(self.reachable(self.Block.IfThen, self.Block.Join))
        self.fp.rule(self.reachable(self.Block.IfElse, self.Block.Join))
        self.fp.rule(self.reachable(self.Block.Join, self.Block.Exit))
    
    