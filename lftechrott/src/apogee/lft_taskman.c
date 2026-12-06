/*
LFTech ROTT: TASK_MAN.C (Apogee Sound System 1.04) for Windows/Linux.

The DOS version reprograms the PC timer chip so it interrupts at the rate
of the fastest task, and on each interrupt adds the timer period to every
task's count, running a task once when its count reaches its own period.
This file keeps exactly that arithmetic, but the "interrupt" is called by
lftapogee.c while it renders music samples, so tasks run at the same
moments in the music as they would on a real PC.

GPL v2 or later, like the rest of the Apogee code.
*/

#include "lft_host.h"
#include <stdlib.h>
#include "task_man.h"
#include "lft_taskman.h"

#define PIT_RATE 1192030L /* the constant TASK_MAN.C uses */

volatile int TS_InInterrupt = 0;

static task TaskList = { &TaskList, &TaskList, NULL, NULL, 0, 0, 0, 0 };
static long TaskServiceRate = 0x10000L;

static void SetClockSpeed( long speed )
   {
   if ( ( speed > 0 ) && ( speed < 0x10000L ) )
      TaskServiceRate = speed;
   else
      TaskServiceRate = 0x10000L;
   }

static long SetTimer( long TickBase )
   {
   long speed = PIT_RATE / TickBase;
   if ( speed < TaskServiceRate )
      SetClockSpeed( speed );
   return speed;
   }

static void SetTimerToMaxTaskRate( void )
   {
   task *ptr;
   long MaxServiceRate = 0x10000L;

   for ( ptr = TaskList.next; ptr != &TaskList; ptr = ptr->next )
      if ( ptr->rate < MaxServiceRate )
         MaxServiceRate = ptr->rate;

   if ( TaskServiceRate != MaxServiceRate )
      SetClockSpeed( MaxServiceRate );
   }

task *TS_ScheduleTask( void ( *Function )( task * ), int rate, int priority,
   void *data )
   {
   task *ptr, *node;

   ptr = calloc( 1, sizeof( task ) );
   if ( ptr == NULL )
      return NULL;

   ptr->TaskService = Function;
   ptr->data = data;
   ptr->rate = SetTimer( rate );
   ptr->count = 0;
   ptr->priority = priority;
   ptr->active = 0;

   // insert by priority, like TS_AddTask
   node = TaskList.next;
   while ( node != &TaskList && node->priority <= priority )
      node = node->next;
   ptr->next = node;
   ptr->prev = node->prev;
   node->prev->next = ptr;
   node->prev = ptr;

   return ptr;
   }

int TS_Terminate( task *NodeToRemove )
   {
   task *ptr;

   for ( ptr = TaskList.next; ptr != &TaskList; ptr = ptr->next )
      {
      if ( ptr == NodeToRemove )
         {
         ptr->prev->next = ptr->next;
         ptr->next->prev = ptr->prev;
         free( ptr );
         SetTimerToMaxTaskRate();
         return TASK_Ok;
         }
      }
   return TASK_Warning;
   }

void TS_Dispatch( void )
   {
   task *ptr;
   for ( ptr = TaskList.next; ptr != &TaskList; ptr = ptr->next )
      ptr->active = 1;
   }

void TS_SetTaskRate( task *Task, int rate )
   {
   Task->rate = SetTimer( rate );
   SetTimerToMaxTaskRate();
   }

void TS_Shutdown( void )
   {
   while ( TaskList.next != &TaskList )
      TS_Terminate( TaskList.next );
   SetClockSpeed( 0 );
   }

long LFT_TS_Period( void )
   {
   return TaskServiceRate;
   }

// one timer interrupt (TS_ServiceSchedule, ASS 1.04: "if", not "while")
void LFT_TS_Interrupt( void )
   {
   task *ptr, *next;

   TS_InInterrupt = 1;
   ptr = TaskList.next;
   while ( ptr != &TaskList )
      {
      next = ptr->next;
      if ( ptr->active )
         {
         ptr->count += TaskServiceRate;
         if ( ptr->count >= ptr->rate )
            {
            ptr->count -= ptr->rate;
            ptr->TaskService( ptr );
            }
         }
      ptr = next;
      }
   TS_InInterrupt = 0;
   }
